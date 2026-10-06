"""Fetch every local model the app needs, once, while online.

The app runs air-gapped (KMRL_OFFLINE=true, the default): models load only
from the Hugging Face cache. Run this on first setup — or on any machine with
internet, then copy ~/.cache/huggingface to the offline machine:

    python scripts/download_models.py

The LLM is separate: `ollama pull qwen2.5:7b-instruct` (Ollama stores its
own models and serves them from localhost, so it needs no change offline).
"""
import os
import sys
from pathlib import Path

# Must precede the app.config import, which otherwise switches the hub off.
os.environ["KMRL_OFFLINE"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402


def main() -> None:
    from sentence_transformers import CrossEncoder, SentenceTransformer

    print(f"embedder  {settings.embed_model}")
    SentenceTransformer(settings.embed_model)
    if settings.reranker_model:
        print(f"reranker  {settings.reranker_model}")
        CrossEncoder(settings.reranker_model)

    print("docling   layout / table / OCR models")
    from docling.datamodel.base_models import InputFormat
    from app.pipeline.convert import _docling
    _docling().initialize_pipeline(InputFormat.PDF)

    if settings.llm_backend == "mlx":
        print(f"mlx       {settings.mlx_model}")
        from huggingface_hub import snapshot_download
        snapshot_download(settings.mlx_model)

    print("\nDone. The app can now run with no network.")


if __name__ == "__main__":
    main()
