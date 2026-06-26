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


def _chunk(text: str, size: int = 1000, overlap: int = 150) -> list[str]:
    """Simple character-window chunking with overlap."""
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start : start + size])
        start += size - overlap
    return chunks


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
