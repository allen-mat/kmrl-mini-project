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


def index_document(doc_id: str, text: str, metadata: dict) -> int:
    """Chunk, embed, and upsert a document. Returns number of chunks indexed."""
    chunks = _chunk(text)
    if not chunks:
        return 0

    embeddings = _embedder().encode(chunks, normalize_embeddings=True).tolist()
    ids = [f"{doc_id}::{i}" for i in range(len(chunks))]
    metadatas = [{**metadata, "doc_id": doc_id, "chunk": i} for i in range(len(chunks))]

    _collection().upsert(
        ids=ids, documents=chunks, embeddings=embeddings, metadatas=metadatas
    )
    return len(chunks)


def search(query: str, k: int = 5) -> list[dict]:
    """Semantic search. Returns top-k chunks with metadata and distance."""
    q_emb = _embedder().encode([query], normalize_embeddings=True).tolist()
    res = _collection().query(query_embeddings=q_emb, n_results=k)

    hits = []
    for doc, meta, dist in zip(
        res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        hits.append({"text": doc, "metadata": meta, "distance": dist})
    return hits
