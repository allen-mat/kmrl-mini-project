"""Hybrid retrieval: vector similarity + lexical overlap (+ optional
cross-encoder rerank).

Pure vector search misses exact identifiers (reference numbers, names,
amounts) that metro documents are full of; pure keyword search misses
paraphrase. Blending both — cheaply, no extra model — measurably improves
grounding for /ask. If `KMRL_RERANKER_MODEL` names a local cross-encoder
(e.g. BAAI/bge-reranker-base) it re-scores the blended shortlist for another
quality step, still fully on-device.
"""
import re

from app.config import settings
from app.pipeline import embed

_WORD = re.compile(r"[a-zA-Z0-9]{3,}")
_STOP = {"the", "and", "for", "with", "about", "what", "which", "were",
         "was", "are", "this", "that", "from", "have", "has", "does",
         "how", "when", "where", "who", "why", "any", "all", "into"}

_RERANKER = None


def _keywords(text: str) -> set[str]:
    return {w.lower() for w in _WORD.findall(text)} - _STOP


def _lexical(query_kw: set[str], chunk: str) -> float:
    if not query_kw:
        return 0.0
    chunk_kw = _keywords(chunk)
    return len(query_kw & chunk_kw) / len(query_kw)


def _cross_encode(query: str, hits: list[dict]) -> list[dict]:
    global _RERANKER
    if _RERANKER is None:
        from sentence_transformers import CrossEncoder
        _RERANKER = CrossEncoder(settings.reranker_model)
    scores = _RERANKER.predict([(query, h["text"]) for h in hits])
    for h, s in zip(hits, scores):
        h["score"] = float(s)
    return hits


def retrieve(query: str, k: int = 6, department: str | None = None,
             doc_type: str | None = None) -> list[dict]:
    """Top-k chunks by blended score. Over-fetches from the vector index,
    rescoring 3x candidates so lexical matches can climb."""
    hits = embed.search(query, k=min(k * 3, 20),
                        department=department, doc_type=doc_type)
    if not hits:
        return []

    q_kw = _keywords(query)
    for h in hits:
        vec_sim = 1.0 - h["distance"]          # chroma cosine distance
        h["score"] = 0.7 * vec_sim + 0.3 * _lexical(q_kw, h["text"])

    if settings.reranker_model:
        hits = _cross_encode(query, hits)

    hits.sort(key=lambda h: h["score"], reverse=True)

    # At most 2 chunks per document, so one long doc can't crowd out the rest.
    out, per_doc = [], {}
    for h in hits:
        d = h["metadata"].get("doc_id", "?")
        if per_doc.get(d, 0) >= 2:
            continue
        per_doc[d] = per_doc.get(d, 0) + 1
        out.append(h)
        if len(out) >= k:
            break
    return out
