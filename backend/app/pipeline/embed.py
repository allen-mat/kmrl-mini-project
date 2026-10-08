"""Embed document chunks and index them in ChromaDB for semantic search.

Uses a small local embedding model (bge-small) so everything runs on the M4
with no API calls. ChromaDB persists to disk under data/chroma_db.
"""
import time
from functools import lru_cache

from app import activity
from app.config import settings
from app.pipeline.chunk import chunk_markdown

log = activity.get_logger("index")


def load_local_model(cls, name: str):
    """Construct a Hugging Face model strictly from the local cache.

    With KMRL_OFFLINE on (the default) the hub never touches the network; a
    model that was never downloaded fails here with the fix spelled out,
    instead of a retry loop against huggingface.co ending in an opaque
    "client has been closed".
    """
    try:
        return cls(name, device=settings.model_device or None)
    except OSError as e:
        if not settings.offline:
            raise
        raise RuntimeError(
            f"Model '{name}' is not in the local cache. Run "
            "`python scripts/download_models.py` once on a machine with "
            "internet, then copy ~/.cache/huggingface to this one."
        ) from e


@lru_cache(maxsize=1)
def _embedder():
    from sentence_transformers import SentenceTransformer

    t0 = time.perf_counter()
    model = load_local_model(SentenceTransformer, settings.embed_model)
    log.info("Embedder %s loaded on %s in %.1fs", settings.embed_model,
             model.device, time.perf_counter() - t0)
    return model


@lru_cache(maxsize=1)
def _collection():
    import chromadb
    from chromadb.config import Settings as ChromaSettings

    # anonymized_telemetry would otherwise try to reach PostHog on startup
    client = chromadb.PersistentClient(
        path=settings.chroma_dir,
        settings=ChromaSettings(anonymized_telemetry=False))
    # New collections use cosine distance. Older ones were created with
    # Chroma's default (squared L2); `_to_cos_dist` makes both read the same.
    return client.get_or_create_collection(
        settings.collection_name, metadata={"hnsw:space": "cosine"})


def _space(col) -> str:
    try:
        cfg = col.configuration_json or {}
        return (cfg.get("hnsw") or {}).get("space") or "l2"
    except Exception:
        return (col.metadata or {}).get("hnsw:space", "l2")


def _to_cos_dist(dist: float, space: str) -> float:
    """Chroma distance -> cosine distance (1 - cos), whatever the metric.

    Vectors are unit-normalised, so squared L2 is exactly 2·(1 - cos). The
    old code read squared L2 as if it were cosine distance, which halved
    every vector hit's similarity relative to the BM25 extras (scored with a
    true dot product) before the blend.
    """
    return dist / 2.0 if space == "l2" else dist


# Bumped on every write to the collection. Consumers that cache anything
# derived from the corpus (the BM25 index) key on this instead of trying to
# infer change from the chunk count, which cannot see an in-place re-index.
_INDEX_VERSION = 0


def index_version() -> int:
    """Monotonic counter of writes to the vector store this process has made.

    Starts from the current chunk count so a fresh process with a warm
    on-disk index still gets a stable, non-zero key.
    """
    global _INDEX_VERSION
    if _INDEX_VERSION == 0:
        try:
            _INDEX_VERSION = _collection().count() + 1
        except Exception:
            _INDEX_VERSION = 1
    return _INDEX_VERSION


def _bump_version() -> None:
    global _INDEX_VERSION
    _INDEX_VERSION = index_version() + 1


def _chunk(text: str, size: int = 1200, overlap: int = 150,
           fits=None) -> list[str]:
    """Structure-aware chunking — see app/pipeline/chunk.py for the rules."""
    return chunk_markdown(text, size=size, overlap=overlap, fits=fits)


def _fits_window(header: str):
    """Predicate: does `header + chunk` fit the embedder's token window?
    Anything longer is silently truncated by the model — invisible to search."""
    model = _embedder()
    limit = model.max_seq_length

    def fits(chunk: str) -> bool:
        ids = model.tokenizer(f"{header}\n{chunk}", verbose=False)["input_ids"]
        return len(ids) <= limit
    return fits


def _chunk_header(metadata: dict) -> str:
    """One identity line prepended to every chunk before embedding/storage.

    A document's filename and subject often carry the only mention of a
    person, project, or ref number ("internship_report_ALLEN.pdf") — without
    this line those tokens are invisible to vector search, BM25, and the
    /ask model alike, so questions naming them come back empty-handed.
    """
    bits = [metadata.get("filename") or "",
            "/".join(x for x in (metadata.get("department"),
                                 metadata.get("doc_type")) if x)]
    if metadata.get("subject"):
        bits.append(str(metadata["subject"]))
    if metadata.get("date"):
        bits.append(str(metadata["date"]))
    return "[Document: " + " — ".join(b for b in bits if b) + "]"


def strip_header(chunk: str) -> str:
    """Chunk text without the `[Document: …]` identity line — that line is
    for the indexes and the model, not for people reading a snippet."""
    if chunk.startswith("[Document:"):
        return chunk.split("\n", 1)[1] if "\n" in chunk else ""
    return chunk


def index_document(doc_id: str, text: str, metadata: dict) -> int:
    """Chunk, embed, and upsert a document. Returns number of chunks indexed."""
    header = _chunk_header(metadata)
    chunks = [f"{header}\n{c}" for c in _chunk(text, fits=_fits_window(header))]
    if not chunks:
        return 0

    # Drop any previous chunks for this doc first: if a re-processed document
    # now chunks shorter, stale high-index chunks would otherwise survive.
    try:
        _collection().delete(where={"doc_id": doc_id})
    except Exception:
        pass

    t0 = time.perf_counter()
    embeddings = _embedder().encode(chunks, normalize_embeddings=True).tolist()
    ids = [f"{doc_id}::{i}" for i in range(len(chunks))]
    metadatas = [{**metadata, "doc_id": doc_id, "chunk": i} for i in range(len(chunks))]

    _collection().upsert(
        ids=ids, documents=chunks, embeddings=embeddings, metadatas=metadatas
    )
    _bump_version()
    log.info("Indexed %d passage%s in %.1fs", len(chunks),
             "" if len(chunks) == 1 else "s", time.perf_counter() - t0)
    return len(chunks)


def doc_chunks(doc_id: str) -> list[dict]:
    """A document's chunks in order: {i, text (no header), embedding}."""
    got = _collection().get(where={"doc_id": doc_id},
                            include=["documents", "metadatas", "embeddings"])
    rows = [{"i": m.get("chunk", 0), "text": strip_header(d),
             "embedding": list(e)}
            for d, m, e in zip(got["documents"], got["metadatas"],
                               got["embeddings"])]
    return sorted(rows, key=lambda r: r["i"])


def update_doc_metadata(doc_id: str, updates: dict) -> int:
    """Patch metadata on every chunk of a document (e.g. after a human
    corrects its labels), so search filters see the fix. Returns chunk count."""
    col = _collection()
    got = col.get(where={"doc_id": doc_id})
    if not got["ids"]:
        return 0
    metadatas = [{**m, **updates} for m in got["metadatas"]]
    col.update(ids=got["ids"], metadatas=metadatas)
    _bump_version()
    return len(got["ids"])


def embed_query(query: str) -> list[float]:
    """Embed a search query, with the model's query instruction prefix.

    BGE embedders are trained with an instruction on the query side only —
    passages are indexed bare, queries get the prefix. Using the bare query
    (as we did before) leaves accuracy on the table.
    """
    text = settings.embed_query_prefix + query
    return _embedder().encode([text], normalize_embeddings=True)[0].tolist()


def search(query: str, k: int = 5, department: str | None = None,
           doc_type: str | None = None) -> list[dict]:
    """Semantic search. Returns top-k chunks with metadata and distance.

    Optional metadata filters narrow the search to one department/type —
    filtering happens inside Chroma, so k results survive the filter.
    """
    q_emb = [embed_query(query)]

    clauses = []
    if department:
        clauses.append({"department": department})
    if doc_type:
        clauses.append({"doc_type": doc_type})
    where = None
    if len(clauses) == 1:
        where = clauses[0]
    elif clauses:
        where = {"$and": clauses}

    col = _collection()
    res = col.query(query_embeddings=q_emb, n_results=k, where=where)

    space = _space(col)
    hits = []
    for cid, doc, meta, dist in zip(
        res["ids"][0], res["documents"][0], res["metadatas"][0],
        res["distances"][0]
    ):
        hits.append({"id": cid, "text": doc, "metadata": meta,
                     "distance": _to_cos_dist(dist, space)})
    return hits


def chunk_count() -> int:
    """Number of chunks in the index (cheap; reported by /system)."""
    return _collection().count()


def corpus() -> tuple[list[str], list[str]]:
    """All chunk ids and texts — the corpus the lexical BM25 index is built
    over. Fine to pull wholesale at this archive's scale (thousands of
    chunks, not millions)."""
    got = _collection().get(include=["documents"])
    return got["ids"], got["documents"]


def fetch_chunks(ids: list[str]) -> list[dict]:
    """Text, metadata and embedding for specific chunk ids — lets the ranker
    score lexical (BM25) candidates on the same vector-similarity scale as
    chunks that came back from a vector query."""
    if not ids:
        return []
    got = _collection().get(
        ids=ids, include=["documents", "metadatas", "embeddings"])
    out = []
    for cid, doc, meta, emb in zip(got["ids"], got["documents"],
                                   got["metadatas"], got["embeddings"]):
        out.append({"id": cid, "text": doc, "metadata": meta,
                    "embedding": list(emb)})
    return out


def similar_to(doc_id: str, k: int = 4) -> list[dict]:
    """Documents related to a given one: query by its first chunk's vector,
    excluding the document itself."""
    col = _collection()
    own = col.get(ids=[f"{doc_id}::0"], include=["embeddings"])
    if own is None or len(own.get("ids", [])) == 0:
        return []
    emb = own["embeddings"][0]
    res = col.query(query_embeddings=[list(emb)], n_results=k + 6,
                    where={"doc_id": {"$ne": doc_id}})

    space = _space(col)
    seen: dict[str, dict] = {}
    for meta, dist in zip(res["metadatas"][0], res["distances"][0]):
        dist = _to_cos_dist(dist, space)
        other = meta.get("doc_id")
        if other and other not in seen:
            seen[other] = {
                "doc_id": other,
                "filename": meta.get("filename"),
                "department": meta.get("department"),
                "doc_type": meta.get("doc_type"),
                "score": round(1 - dist, 4),
            }
        if len(seen) >= k:
            break
    return list(seen.values())


def _duplicate_pairs(doc_vecs: dict[str, list[float]],
                     threshold: float) -> list[dict]:
    """Pairwise cosine over doc-level vectors; pure so tests can hit it."""
    import numpy as np

    ids = list(doc_vecs)
    if len(ids) < 2:
        return []
    mat = np.asarray([doc_vecs[i] for i in ids], dtype=float)
    mat = mat / np.clip(np.linalg.norm(mat, axis=1, keepdims=True), 1e-9, None)
    sims = mat @ mat.T
    pairs = []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            score = float(sims[i, j])
            if score >= threshold:
                pairs.append({"a": ids[i], "b": ids[j],
                              "score": round(score, 4)})
    pairs.sort(key=lambda p: -p["score"])
    return pairs


_DUP_CACHE: dict = {}


def find_duplicates(threshold: float = 0.9) -> list[dict]:
    """Cached on (index version, threshold): the pairwise pass pulls every
    embedding in the store, and the Documents screen asks on each visit
    although the answer only changes when the index does."""
    key = (index_version(), threshold)
    if key not in _DUP_CACHE:
        _DUP_CACHE.clear()
        _DUP_CACHE[key] = _find_duplicates(threshold)
    return [dict(p) for p in _DUP_CACHE[key]]


def _find_duplicates(threshold: float = 0.9) -> list[dict]:
    """Likely duplicate / near-duplicate document pairs across the archive.

    A messy archive accumulates re-uploads, scans of the same circular, and
    renamed copies. Exact copies are already deduplicated by content-hash doc
    ids, so anything this finds is a NEAR duplicate: same document at a
    different scan quality, a revised copy, etc. Each document is represented
    by the mean of its chunk embeddings.
    """
    import numpy as np

    col = _collection()
    data = col.get(include=["embeddings", "metadatas"])
    vec_sum: dict[str, "np.ndarray"] = {}
    counts: dict[str, int] = {}
    meta_by_doc: dict[str, dict] = {}
    for emb, meta in zip(data["embeddings"], data["metadatas"]):
        d = meta.get("doc_id")
        if not d:
            continue
        v = np.asarray(emb, dtype=float)
        vec_sum[d] = vec_sum.get(d, 0) + v
        counts[d] = counts.get(d, 0) + 1
        meta_by_doc.setdefault(d, {
            "doc_id": d,
            "filename": meta.get("filename"),
            "department": meta.get("department"),
            "doc_type": meta.get("doc_type"),
        })

    doc_vecs = {d: (vec_sum[d] / counts[d]).tolist() for d in vec_sum}
    return [{"score": p["score"],
             "documents": [meta_by_doc[p["a"]], meta_by_doc[p["b"]]]}
            for p in _duplicate_pairs(doc_vecs, threshold)]
