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

    _malayalam_ocr()

    if settings.whisper_model:
        print(f"whisper   {settings.whisper_model}")
        from faster_whisper import WhisperModel
        WhisperModel(settings.whisper_model, device="cpu", compute_type="int8")

    if settings.llm_backend == "mlx":
        print(f"mlx       {settings.mlx_model}")
        from huggingface_hub import snapshot_download
        snapshot_download(settings.mlx_model)

    print("\nDone. The app can now run with no network.")


def _malayalam_ocr() -> None:
    """Tesseract's Malayalam model, next to its English one, so scanned
    bilingual documents (e-stamp papers, circulars) read both scripts."""
    import shutil
    import subprocess
    import urllib.request

    try:
        out = subprocess.run(["tesseract", "--list-langs"],
                             capture_output=True, text=True).stdout
    except FileNotFoundError:
        print("tesseract not installed — brew install tesseract")
        return
    if "\nmal" in out:
        print("tesseract Malayalam model already installed")
        return
    first = out.splitlines()[0]
    tessdata = first[first.find('"') + 1:first.rfind('"')]
    url = ("https://github.com/tesseract-ocr/tessdata_best/raw/main/"
           "mal.traineddata")
    print(f"tesseract Malayalam model -> {tessdata}")
    with urllib.request.urlopen(url) as r, \
            open(Path(tessdata) / "mal.traineddata", "wb") as f:
        shutil.copyfileobj(r, f)


if __name__ == "__main__":
    main()
