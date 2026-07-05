"""Central configuration. Override any value via environment variables."""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# project_root/backend/app/config.py -> project_root
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KMRL_", env_file=".env")

    # Local LLM (Ollama by default). Swap to an MLX server later if desired.
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b-instruct"

    # Inference backend: "ollama" (default) or "mlx". The MLX backend runs the
    # 4-bit base model in-process with an optional LoRA adapter — this is how we
    # measure the fine-tuned classifier on the same test set (base vs adapter,
    # apples-to-apples) without standing up a server.
    llm_backend: str = "ollama"
    mlx_model: str = "mlx-community/Qwen2.5-7B-Instruct-4bit"
    mlx_adapter_path: str | None = None

    # Embeddings (local, small)
    embed_model: str = "BAAI/bge-small-en-v1.5"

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

    # Watch data/inbox and auto-process anything dropped there.
    watch_inbox: bool = True

    # Tesseract language(s) for scanned docs. For Malayalam scans:
    #   brew install tesseract-lang   then KMRL_OCR_LANGUAGES=eng+mal
    ocr_languages: str = "eng"

    # Optional cross-encoder reranker for search/ask retrieval (local model,
    # ~1 GB download on first use). Empty = disabled, lexical hybrid only.
    reranker_model: str = ""

    # Known KMRL departments / doc types (used by the classifier).
    # Expand these as you learn the real taxonomy.
    departments: list[str] = [
        "Engineering", "Operations", "Maintenance", "Safety",
        "Finance", "HR", "Procurement", "Legal", "Administration",
    ]
    doc_types: list[str] = [
        "Report", "Circular", "Invoice", "Drawing", "Manual",
        "Correspondence", "MinutesOfMeeting", "Policy", "Tender",
    ]


settings = Settings()
