"""Rebuild the Chroma index from the SQLite store — no re-conversion, no LLM.

Use after changing the embedding model, e.g. to make Malayalam text properly
searchable with a multilingual embedder:

    KMRL_EMBED_MODEL=BAAI/bge-m3 python scripts/reindex.py

Every document's stored markdown (or CAD indexable metadata) is re-chunked
and re-embedded with the current settings. The old collection is replaced.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import store                      # noqa: E402
from app.config import settings            # noqa: E402
from app.pipeline import embed             # noqa: E402


def main() -> None:
    docs = store.list_documents(limit=100000)
    print(f"Re-indexing {len(docs)} documents with "
          f"embed_model={settings.embed_model}")

    # clear the collection (chroma rejects an empty where-filter; use ids)
    col = embed._collection()
    old = col.get(include=[])["ids"]
    if old:
        col.delete(ids=old)
    done = 0
    for d in docs:
        full = store.get_document(d["doc_id"])
        if full["kind"] == "cad":
            text = json.dumps(full.get("cad_meta") or {})
            meta = {"filename": full["filename"], "asset_type": "cad_drawing",
                    "department": "Engineering", "doc_type": "Drawing"}
        else:
            text = full.get("markdown") or ""
            meta = {"filename": full["filename"],
                    "department": full["department"],
                    "doc_type": full["doc_type"],
                    "date": full["date"] or "",
                    "subject": full["subject"]}
        if not text.strip():
            continue
        n = embed.index_document(full["doc_id"], text, meta)
        done += 1
        print(f"  [{done}/{len(docs)}] {full['filename']} ({n} chunks)")
    print("Done. Search now uses the new embedding space.")


if __name__ == "__main__":
    main()
