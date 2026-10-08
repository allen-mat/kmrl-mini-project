"""Central configuration. Override any value via environment variables."""
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# project_root/backend/app/config.py -> project_root
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KMRL_", env_file=".env")

    # Air-gapped operation. The embedder, reranker, Docling layout models and
    # MLX weights all come from the Hugging Face cache; without this, every
    # model load first asks huggingface.co whether a newer revision exists,
    # and with no network that check retries and then crashes the load —
    # which is why search, /ask and uploads all failed offline. On a new
    # machine, run scripts/download_models.py once with internet first.
    offline: bool = True

    # Local LLM (Ollama by default). Swap to an MLX server later if desired.
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b-instruct"

    # How long Ollama keeps the model in memory after a request. The default
    # (5m) means the first upload after a quiet spell pays a full model
    # reload; 30m keeps it warm across a working session.
    llm_keep_alive: str = "30m"

    # Reasoning ("thinking") mode. Newer instruct models — Qwen3, Granite 4.2
    # — think by default, spending hundreds of hidden tokens before the
    # answer. On classification that is pure latency: measured on this
    # machine, granite4.2:3b went from ~43s to under 1s per document with
    # thinking off, and got the same labels. Leave it off for the pipeline;
    # turn it on only if a harder task ever justifies the cost.
    llm_think: bool = False

    # Show "Add to Google Calendar" on deadlines. That button opens Google
    # Calendar in the browser with the deadline's text and source filename
    # filled in — i.e. it sends that text to Google when a person clicks it.
    # Nothing is sent otherwise. Turn off where even deadline titles must
    # stay on the machine; Apple Calendar and .ics files are fully local.
    calendar_google: bool = True

    # Watch memory pressure and swapping; when tight, unload other Ollama
    # models and warn in the Activity log (app/memory.py).
    memory_watchdog: bool = True

    # Write the activity log to data/kmrl.log as well as the live view.
    log_file: bool = True

    # Load Docling and the LLM at startup, not on the first upload. Costs
    # ~5 GB of RAM from launch instead of from first use; turn off when
    # running the API only for search.
    warm_pipeline: bool = True

    # Inference backend: "ollama" (default), "mlx", or "openai".
    #   ollama — local HTTP daemon; the laptop deployment
    #   mlx    — in-process Apple silicon; runs the fine-tuned LoRA adapter,
    #            which is how we measure base vs adapter apples-to-apples
    #   openai — any OpenAI-compatible server (vLLM, llama.cpp, TGI, LM
    #            Studio, a hosted endpoint). This is the scale-up path: the
    #            same code runs against a KMRL GPU server by setting two env
    #            vars. Nothing about the pipeline changes.
    llm_backend: str = "ollama"
    mlx_model: str = "mlx-community/Qwen2.5-7B-Instruct-4bit"
    mlx_adapter_path: str | None = None

    # OpenAI-compatible backend. `openai_base_url` must include /v1.
    # A self-hosted vLLM needs no key; leave it empty.
    openai_base_url: str = "http://localhost:8000/v1"
    openai_model: str = ""          # empty -> falls back to llm_model
    openai_api_key: str = ""

    # Embeddings (local, small)
    embed_model: str = "BAAI/bge-small-en-v1.5"

    # Where the embedder and reranker run. "cpu" by default, because on
    # Apple silicon PyTorch's GPU (MPS) allocator reserves far more than the
    # models need: measured on the 16 GB Air, the two small models took
    # 2.9 GB on "mps" against 0.69 GB on "cpu", and the backend grew to
    # 5.9 GB during a session — as much as the LLM itself, and the main
    # cause of the swapping that makes answers take minutes. The cost is
    # ~0.2 s more per search (rerank 16 passages: 369 -> 581 ms); embedding
    # is a wash (160 chunks 1.5 s -> 1.8 s, a query 11 -> 5 ms).
    # "" lets PyTorch pick (mps/cuda) — right on a machine with real VRAM.
    model_device: str = "cpu"

    # BGE models are trained with an instruction prefixed to *queries* (never
    # to indexed passages); skipping it costs measurable retrieval accuracy.
    # Set to "" if you switch to an embedder that doesn't use one.
    embed_query_prefix: str = ("Represent this sentence for searching "
                               "relevant passages: ")

    # Vector store
    chroma_dir: str = str(PROJECT_ROOT / "data" / "chroma_db")
    collection_name: str = "kmrl_docs"

    # Data paths
    samples_dir: str = str(PROJECT_ROOT / "data" / "samples")
    archive_dir: str = str(PROJECT_ROOT / "data" / "archive")
    organized_dir: str = str(PROJECT_ROOT / "data" / "organized")
    inbox_dir: str = str(PROJECT_ROOT / "data" / "inbox")

    # Auth (local, demo-grade): role-based login backed by SQLite. Tokens are
    # HMAC-signed with a secret persisted under data/ on first run. Disable
    # entirely (tests, quick hacking) with KMRL_REQUIRE_AUTH=false.
    require_auth: bool = True
    auth_secret: str = ""          # empty -> generated + persisted in data/
    token_ttl_hours: int = 12

    # Largest file the upload screen accepts. Uploads are streamed to disk
    # and refused (413) past this, instead of being read whole into memory.
    max_upload_mb: int = 200

    # Watch data/inbox and auto-process anything dropped there.
    watch_inbox: bool = True

    # Tesseract language(s) for scanned docs. "auto" = English plus
    # Malayalam whenever Tesseract has the Malayalam model (Kerala archives
    # are bilingual: e-stamp papers, circulars). scripts/download_models.py
    # installs it. Measured on a scanned agreement: same English quality,
    # ~0.7 s more on a page with Malayalam. Or set e.g. "eng" explicitly.
    ocr_languages: str = "auto"

    # Summaries of long documents. "fast": pick the most representative
    # passages (opening, closing, deadline-bearing, and a spread across the
    # document by embedding) and summarize them in ONE model call — about
    # 25s whatever the length. "thorough": summarize every section and then
    # combine them — reads everything, but one call per ~6,000 characters
    # (a 95-page report: ~29 calls, several minutes).
    summary_mode: str = "fast"

    # PDFs with at least this many pages skip Docling (layout models, ~0.25s
    # a page) for a direct text-layer read (~0.01s a page); scanned ones are
    # OCR'd in parallel. Shorter PDFs keep Docling's table handling.
    fast_pdf_min_pages: int = 6

    # Cross-encoder reranker for search/ask retrieval (local model, ~1 GB
    # download on first use). A cross-encoder reads query+chunk together and
    # is the single biggest retrieval-quality lever we have. Set
    # KMRL_RERANKER_MODEL="" to disable (lexical hybrid only).
    reranker_model: str = "BAAI/bge-reranker-base"

    # How much of each passage the reranker reads, in tokens. Cost is
    # roughly linear in this. On the search eval, 256 scored the same as
    # 512 or better (hit@1 95.2% vs 90.5%, MRR 0.976 vs 0.952) and, with
    # half precision on Apple GPU, cut rerank time 591 -> 364 ms.
    reranker_max_tokens: int = 256

    # Voice questions on the Ask screen (pipeline/transcribe.py): local
    # Whisper on the CPU. "" turns the microphone off. small.en is more
    # accurate but ~3x slower (2.7 s vs 0.9 s for 7 s of speech).
    whisper_model: str = "base.en"
    whisper_max_seconds: int = 120

    # Known KMRL departments / doc types (used by the classifier).
    # Expand these as you learn the real taxonomy.
    departments: list[str] = [
        "Engineering", "Operations", "Maintenance", "Safety",
        "Finance", "HR", "Procurement", "Legal", "Administration",
    ]
    doc_types: list[str] = [
        "Report", "Circular", "Invoice", "Drawing", "Manual",
        "Correspondence", "MinutesOfMeeting", "Policy", "Tender",
        # Public/passenger notices (lift closures, extended timings). Added
        # 2026-10-08: without it a passenger notice was forced into
        # Correspondence. Frozen-test-set accuracy with qwen3:8b unchanged
        # (100% dept / 90.5% type / 90.5% joint, with and without it).
        "Notice",
    ]


settings = Settings()

# Must run before huggingface_hub is first imported: it reads these flags into
# module constants at import time. Every entrypoint imports this module first.
if settings.offline:
    for _var in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE",
                 "HF_DATASETS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY"):
        os.environ.setdefault(_var, "1")
    os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")    # chromadb
