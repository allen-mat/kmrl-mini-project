"""Measure semantic-search relevance on the frozen synthetic test set.

This is the Week-7 search metric (the retrieval analogue of
evaluate_classifier.py): 21 hand-written natural-language queries, one per
test document, stored in data/dataset/search_queries.jsonl. The corpus is
train+test (42 docs) indexed into an EPHEMERAL Chroma collection — the app's
persistent index is never touched — using the exact same chunker and embedder
the app uses, so the numbers reflect real search behaviour.

Queries deliberately paraphrase (they are not substrings of the documents),
and the hard dataset makes many docs near-neighbours on purpose (several
"maintenance approval" and "emergency response" docs), so this is a genuine
relevance test, not string matching.

Reports doc-level hit@1 / hit@3 / hit@5 and MRR. Use --size/--overlap to
compare chunking configurations ("tune embeddings/chunking" roadmap item).

TWO MODES, and the difference matters:

  --mode vector    (default) pure dense retrieval, nothing else. Isolates the
                   embedder and the chunker, so a chunking sweep measures the
                   chunker rather than the reranker's ability to paper over it.
  --mode pipeline  the retrieval the APP actually performs: query prefix,
                   BM25 union, blended scoring, cross-encoder rerank.

Any number you quote as "search accuracy" must come from --mode pipeline.
The stored `search_baseline.json` predates the hybrid/rerank work and was
measured in vector mode, so it describes a code path the app no longer takes.

Usage:
    python scripts/evaluate_search.py --mode pipeline       # the real number
    python scripts/evaluate_search.py                       # embedder only
    python scripts/evaluate_search.py --size 600 --overlap 75 --label search_600
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline import embed as embed_mod  # noqa: E402
from app.pipeline.embed import _chunk, _embedder  # noqa: E402

DATASET_DIR = Path(settings.samples_dir).parent / "dataset"
RESULTS_DIR = Path(settings.samples_dir).parent / "results"


def load_corpus() -> dict[str, dict]:
    docs = {}
    for split in ("train", "test"):
        path = DATASET_DIR / f"{split}.jsonl"
        for i, line in enumerate(path.read_text().splitlines()):
            rec = json.loads(line)
            docs[f"{split}:{i}"] = rec
    return docs


def build_index(docs: dict[str, dict], size: int, overlap: int):
    import chromadb

    client = chromadb.EphemeralClient()
    coll = client.create_collection("search_eval")
    ids, texts, metas = [], [], []
    for doc_id, rec in docs.items():
        for j, c in enumerate(_chunk(rec["text"], size=size, overlap=overlap)):
            ids.append(f"{doc_id}::{j}")
            texts.append(c)
            metas.append({"doc_id": doc_id})
    emb = _embedder().encode(texts, normalize_embeddings=True).tolist()
    coll.add(ids=ids, documents=texts, embeddings=emb, metadatas=metas)
    return coll, len(ids)


def rank_of_target(coll, query: str, target: str, k: int = 20) -> int | None:
    """1-based rank of the target doc (best chunk wins); None if not in top-k."""
    q = _embedder().encode([query], normalize_embeddings=True).tolist()
    res = coll.query(query_embeddings=q, n_results=k)
    seen: list[str] = []
    for meta in res["metadatas"][0]:
        d = meta["doc_id"]
        if d not in seen:
            seen.append(d)
        if d == target:
            return seen.index(d) + 1
    return None


def rank_of_target_pipeline(query: str, target: str, k: int = 20) -> int | None:
    """Same measurement, but through rank.retrieve() — the app's real path.

    Everything downstream of the vector query (BM25 union, blend, rerank)
    only exists in that function, so measuring around it reports on code the
    users never touch.
    """
    from app.pipeline import rank

    hits = rank.retrieve(query, k=k)
    seen: list[str] = []
    for h in hits:
        d = h["metadata"]["doc_id"]
        if d not in seen:
            seen.append(d)
        if d == target:
            return seen.index(d) + 1
    return None


def install_ephemeral(coll, docs: dict[str, dict]) -> None:
    """Point the pipeline's singletons at the eval's throwaway collection.

    rank.retrieve() reads the app's persistent index and filters by the
    documents SQLite says are visible. For an eval neither is right, so both
    are redirected here — the alternative is polluting the real archive with
    synthetic training documents.
    """
    from app import store
    from app.pipeline import rank

    embed_mod._collection.cache_clear()
    embed_mod._collection = lambda: coll
    store.visible_doc_ids = lambda: set(docs)
    rank._BM25.update({"key": None, "index": None, "ids": []})
    embed_mod.index_version = lambda: 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=1200, help="chunk size (chars)")
    ap.add_argument("--overlap", type=int, default=150, help="chunk overlap (chars)")
    ap.add_argument("--mode", choices=("vector", "pipeline"), default="vector",
                    help="vector = embedder only; pipeline = the app's real "
                         "hybrid + rerank retrieval")
    ap.add_argument("--label", default="search_baseline")
    args = ap.parse_args()

    queries = [json.loads(l) for l in
               (DATASET_DIR / "search_queries.jsonl").read_text().splitlines()]
    docs = load_corpus()
    coll, n_chunks = build_index(docs, args.size, args.overlap)
    print(f"Indexed {len(docs)} docs / {n_chunks} chunks "
          f"(size={args.size}, overlap={args.overlap}, mode={args.mode})")
    if args.mode == "pipeline":
        install_ephemeral(coll, docs)

    hits = {1: 0, 3: 0, 5: 0}
    rr_sum = 0.0
    misses = []
    for i, q in enumerate(queries):
        target = f"test:{q['target']}"
        rank = (rank_of_target_pipeline(q["query"], target)
                if args.mode == "pipeline"
                else rank_of_target(coll, q["query"], target))
        for k in hits:
            hits[k] += (rank is not None and rank <= k)
        rr_sum += (1 / rank) if rank else 0
        mark = "OK" if rank == 1 else f"rank={rank}"
        print(f"  [{i + 1}/{len(queries)}] {mark:>7}  {q['query'][:60]}")
        if rank != 1:
            misses.append({"query": q["query"], "target": target, "rank": rank})

    n = len(queries)
    result = {
        "label": args.label,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode,
        "embed_model": settings.embed_model,
        "reranker_model": settings.reranker_model if args.mode == "pipeline"
                          else None,
        "chunk_size": args.size,
        "chunk_overlap": args.overlap,
        "n_docs": len(docs),
        "n_chunks": n_chunks,
        "n_queries": n,
        "hit_at_1": round(hits[1] / n, 4),
        "hit_at_3": round(hits[3] / n, 4),
        "hit_at_5": round(hits[5] / n, 4),
        "mrr": round(rr_sum / n, 4),
        "misses": misses,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = RESULTS_DIR / f"{args.label}.json"
    out.write_text(json.dumps(result, indent=2))
    print(f"\nhit@1={result['hit_at_1']:.1%}  hit@3={result['hit_at_3']:.1%}  "
          f"hit@5={result['hit_at_5']:.1%}  MRR={result['mrr']:.3f}")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
