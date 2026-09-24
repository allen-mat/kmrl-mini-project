"""Embed document chunks and index them in ChromaDB for semantic search.

Uses a small local embedding model (bge-small) so everything runs on the M4
with no API calls. ChromaDB persists to disk under data/chroma_db.
"""
from functools import lru_cache

from app.config import settings


@lru_cache(maxsize=1)
def _embedder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(settings.embed_model)


@lru_cache(maxsize=1)
def _collection():
    import chromadb

    client = chromadb.PersistentClient(path=settings.chroma_dir)
    return client.get_or_create_collection(settings.collection_name)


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


def _chunk(text: str, size: int = 1200, overlap: int = 150) -> list[str]:
    """Markdown-aware chunking: split on headings, then pack paragraphs.

    Retrieval quality beats model size, and chunk boundaries are the first
    lever: a chunk that respects document structure (a section, a table, a
    contiguous run of paragraphs) embeds far better than an arbitrary
    character window sliced mid-sentence.
    """
    # 1) split into blocks at headings, keeping each heading attached to the
    #    content that follows it.
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("#") and current:
            blocks.append("\n".join(current).strip())
            current = [line]
        else:
            current.append(line)
    if current:
        blocks.append("\n".join(current).strip())

    # split oversized blocks on paragraph boundaries
    paras: list[str] = []
    for b in blocks:
        if len(b) <= size:
            if b:
                paras.append(b)
        else:
            for p in b.split("\n\n"):
                p = p.strip()
                if p:
                    paras.append(p)

    # 2) pack blocks into chunks up to `size`, with a tail-overlap between
    #    consecutive chunks for context continuity.
    chunks: list[str] = []
    buf = ""
    for p in paras:
        if buf and len(buf) + len(p) + 2 > size:
            chunks.append(buf)
            # a heading starts its chunk clean; prose gets a tail-overlap
            # from the previous chunk for context continuity.
            if overlap and not p.lstrip().startswith("#"):
                buf = buf[-overlap:] + "\n\n" + p
            else:
                buf = p
        else:
            buf = f"{buf}\n\n{p}" if buf else p
    if buf.strip():
        chunks.append(buf)

    # 3) hard-split any pathological chunk (single huge paragraph/table row)
    final: list[str] = []
    for c in chunks:
        while len(c) > size * 2:
            final.append(c[: size * 2])
            c = c[size * 2 - overlap:]
        final.append(c)
    return [c for c in final if c.strip()]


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


def index_document(doc_id: str, text: str, metadata: dict) -> int:
    """Chunk, embed, and upsert a document. Returns number of chunks indexed."""
    header = _chunk_header(metadata)
    chunks = [f"{header}\n{c}" for c in _chunk(text)]
    if not chunks:
        return 0

    # Drop any previous chunks for this doc first: if a re-processed document
    # now chunks shorter, stale high-index chunks would otherwise survive.
    try:
        _collection().delete(where={"doc_id": doc_id})
    except Exception:
        pass

    embeddings = _embedder().encode(chunks, normalize_embeddings=True).tolist()
    ids = [f"{doc_id}::{i}" for i in range(len(chunks))]
    metadatas = [{**metadata, "doc_id": doc_id, "chunk": i} for i in range(len(chunks))]

    _collection().upsert(
        ids=ids, documents=chunks, embeddings=embeddings, metadatas=metadatas
    )
    _bump_version()
    return len(chunks)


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

    res = _collection().query(query_embeddings=q_emb, n_results=k,
                              where=where)

    hits = []
    for doc, meta, dist in zip(
        res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        hits.append({"text": doc, "metadata": meta, "distance": dist})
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

    seen: dict[str, dict] = {}
    for meta, dist in zip(res["metadatas"][0], res["distances"][0]):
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


def find_duplicates(threshold: float = 0.9) -> list[dict]:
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
