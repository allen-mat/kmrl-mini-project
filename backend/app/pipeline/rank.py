"""Hybrid retrieval: vector search ∪ BM25 lexical search, blended scoring,
then a cross-encoder rerank.

Pure vector search misses exact identifiers (reference numbers, names,
amounts) that metro documents are full of; pure keyword search misses
paraphrase. Earlier versions only *re-scored* vector hits with a lexical
overlap — so a chunk the vector search missed entirely could never surface.
Now BM25 runs as a first-class candidate source over the whole corpus and
its hits join the pool.

The cross-encoder (settings.reranker_model, local) reads query+chunk
together and re-scores the shortlist — the biggest single quality lever.
Set KMRL_RERANKER_MODEL="" to fall back to the blended score alone.
"""
import math
import re
import threading
import time
from collections import OrderedDict

from app import activity, store
from app.config import settings
from app.pipeline import embed

log = activity.get_logger("search")

# Latin words of 3+ characters, and Malayalam words of 2+ (a Malayalam
# syllable is several code points). Latin-only tokens left every Malayalam
# word out of the keyword half of search.
_WORD = re.compile(r"[a-zA-Z0-9]{3,}|[\u0D00-\u0D7F\u200c\u200d]{2,}")
_STOP = {"the", "and", "for", "with", "about", "what", "which", "were",
         "was", "are", "this", "that", "from", "have", "has", "does",
         "how", "when", "where", "who", "why", "any", "all", "into"}

_RERANKER = None

# BM25 index over every chunk, rebuilt whenever the index changes. Keyed on
# an explicit write counter, not on chunk_count(): re-processing a document
# deletes and re-adds its chunks under the SAME ids, so both the count and
# the id set come back identical while the text underneath has changed. Only
# a write counter catches an edit that happens to preserve the chunk count —
# otherwise the lexical half of retrieval serves the old document forever.
_BM25: dict = {"key": None, "index": None, "ids": []}

# Cross-encoding is linear in pool size (~60 ms a passage on this machine,
# which is most of a search's latency); rerank only this many of the best
# blended candidates so search and /ask stay interactive. 16 vs 24 scored
# identically on the search eval (hit@1 90.5%, MRR 0.952) at 2/3 the cost.
_RERANK_POOL = 16

# Recent results, keyed on the query, its filters, and the state of the
# index. Re-running a recent search (the history chips, the Ask screen's
# follow-ups) then costs nothing, and any write to the index or change to
# what is visible changes the key, so a cached answer is never stale.
_CACHE: "OrderedDict[tuple, list[dict]]" = OrderedDict()
_CACHE_SIZE = 64
_CACHE_LOCK = threading.Lock()


def _tokens(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(text) if w.lower() not in _STOP]


def _keywords(text: str) -> set[str]:
    return set(_tokens(text))


def _lexical(query_kw: set[str], chunk: str) -> float:
    if not query_kw:
        return 0.0
    chunk_kw = _keywords(chunk)
    return len(query_kw & chunk_kw) / len(query_kw)


def _bm25_index():
    key = embed.index_version()
    if _BM25["key"] != key:
        from rank_bm25 import BM25Okapi

        ids, texts = embed.corpus()
        _BM25["key"] = key
        _BM25["ids"] = ids
        _BM25["index"] = BM25Okapi([_tokens(t) for t in texts]) if ids else None
    return _BM25["index"], _BM25["ids"]


def _bm25_ids(query: str, n: int = 10) -> list[str]:
    """Chunk ids of the top-n BM25 matches (positive scores only)."""
    index, ids = _bm25_index()
    toks = _tokens(query)
    if index is None or not toks:
        return []
    scores = index.get_scores(toks)
    order = sorted(range(len(ids)), key=lambda i: scores[i], reverse=True)
    return [ids[i] for i in order[:n] if scores[i] > 0]


def _reranker():
    global _RERANKER
    if _RERANKER is None:
        from sentence_transformers import CrossEncoder
        t0 = time.perf_counter()
        model = embed.load_local_model(CrossEncoder, settings.reranker_model)
        model.max_length = settings.reranker_max_tokens
        if str(model.device).startswith(("mps", "cuda")):
            model.model.half()        # GPU only: fp16 on CPU is slower
        _RERANKER = model
        log.info("Reranker %s loaded on %s in %.1fs (reads %d tokens a "
                 "passage)", settings.reranker_model, model.device,
                 time.perf_counter() - t0, settings.reranker_max_tokens)
    return _RERANKER


def _cross_encode(query: str, hits: list[dict]) -> list[dict]:
    import torch

    # Ask for raw logits and apply the sigmoid here, exactly once.
    # sentence-transformers >= 3 already applies a sigmoid by default, so the
    # old code's second sigmoid squeezed every score into 50-73% — ordering
    # survived, but the "% match" the UI shows was meaningless.
    scores = _reranker().predict([(query, h["text"]) for h in hits],
                                 batch_size=8,
                                 activation_fn=torch.nn.Identity())
    for h, s in zip(hits, scores):
        h["logit"] = float(s)
        h["score"] = 1.0 / (1.0 + math.exp(-float(s)))
    return hits


# Below this reranker probability a passage is unrelated to the query
# (same cut /ask prunes at). Search marks such results as weak.
WEAK_SCORE = 0.02


def match_percent(hit: dict) -> float:
    """The 0-1 "match" shown to people.

    The reranker's probability saturates: any passage on the right topic
    scores 99-100%, so the top two results of "how long is CCTV footage
    kept" both read 100% although one is the circular and the other a
    report that mentions CCTV in passing. Spreading the raw logit (÷4) keeps
    the same order and the same 50% midpoint while letting a strong match
    (~95%) stand clear of a passing mention (~80%).
    """
    if "logit" in hit:
        return 1.0 / (1.0 + math.exp(-hit["logit"] / 4.0))
    return hit["score"]


def retrieve(query: str, k: int = 6, department: str | None = None,
             doc_type: str | None = None,
             max_per_doc: int = 2) -> list[dict]:
    """Top-k chunks: vector ∪ BM25 candidates, blended score, reranked.

    `max_per_doc` caps passages per document so one long report can't crowd
    out the rest; questions that count or compare across one document
    (/ask) raise it.
    """
    visible = store.visible_doc_ids()
    key = (query.strip().lower(), k, department, doc_type, max_per_doc,
           embed.index_version(), hash(frozenset(visible)),
           settings.reranker_model)
    with _CACHE_LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            log.debug("“%s” served from cache", query[:80])
            return [dict(h) for h in _CACHE[key]]

    t0 = time.perf_counter()
    timings: dict[str, float] = {}
    out = _retrieve(query, k, department, doc_type, visible, timings,
                    max_per_doc)
    total = time.perf_counter() - t0
    log.info("Search “%s” → %d passage%s from %d doc%s in %.2fs (%s)",
             query[:80], len(out), "" if len(out) == 1 else "s",
             len({h["metadata"].get("doc_id") for h in out}),
             "" if len({h["metadata"].get("doc_id") for h in out}) == 1
             else "s", total,
             ", ".join(f"{k} {v * 1000:.0f}ms" for k, v in timings.items()),
             extra={"ms": total * 1000})
    with _CACHE_LOCK:
        _CACHE[key] = [dict(h) for h in out]
        while len(_CACHE) > _CACHE_SIZE:
            _CACHE.popitem(last=False)
    return out


def _retrieve(query: str, k: int, department: str | None,
              doc_type: str | None, visible: set[str],
              timings: dict[str, float], max_per_doc: int = 2) -> list[dict]:
    t = time.perf_counter()
    # A reranker fixes ordering, so give it a wide pool to order.
    pool = min(k * 5, 50) if settings.reranker_model else min(k * 3, 20)
    hits = embed.search(query, k=pool, department=department,
                        doc_type=doc_type)
    timings["vector"] = time.perf_counter() - t

    # Union in lexical candidates the vector search missed entirely —
    # this is what rescues exact-identifier queries (ref numbers, amounts).
    t = time.perf_counter()
    # dedupe on the store's own chunk ids, not ids rebuilt from metadata
    seen = {h["id"] for h in hits}
    extra = [cid for cid in _bm25_ids(query, n=10) if cid not in seen]
    if extra:
        import numpy as np

        q_emb = np.asarray(embed.embed_query(query))
        for ch in embed.fetch_chunks(extra):
            meta = ch["metadata"]
            if department and meta.get("department") != department:
                continue
            if doc_type and meta.get("doc_type") != doc_type:
                continue
            # same scale as chroma's cosine distance (vectors normalized)
            dist = 1.0 - float(q_emb @ np.asarray(ch["embedding"]))
            hits.append({"id": ch["id"], "text": ch["text"], "metadata": meta,
                         "distance": dist})
    timings["bm25"] = time.perf_counter() - t

    if not hits:
        return []

    hits = [h for h in hits if h["metadata"].get("doc_id") in visible]
    if not hits:
        return []

    q_kw = _keywords(query)
    for h in hits:
        vec_sim = 1.0 - h["distance"]          # cosine distance (embed.search)
        h["score"] = 0.7 * vec_sim + 0.3 * _lexical(q_kw, h["text"])
    hits.sort(key=lambda h: h["score"], reverse=True)

    if settings.reranker_model:
        t = time.perf_counter()
        hits = _cross_encode(query, hits[:_RERANK_POOL])
        hits.sort(key=lambda h: h["score"], reverse=True)
        timings["rerank"] = time.perf_counter() - t

    # At most max_per_doc chunks a document, so one long doc can't crowd out
    # the rest.
    out, per_doc = [], {}
    for h in hits:
        d = h["metadata"].get("doc_id", "?")
        if per_doc.get(d, 0) >= max_per_doc:
            continue
        per_doc[d] = per_doc.get(d, 0) + 1
        out.append(h)
        if len(out) >= k:
            break
    return out
