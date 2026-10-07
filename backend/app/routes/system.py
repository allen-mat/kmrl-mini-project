"""System introspection: what exactly is this deployment running?

The air-gapped story is the project's core claim, so the UI needs a screen
that proves it: which inference backend (Ollama server vs in-process MLX),
which models, whether a fine-tuned adapter is loaded, and the size of the
local index. Everything reported here lives on this machine.
"""
from fastapi import APIRouter

from app import store
from app.config import settings

router = APIRouter(tags=["system"])


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def _inference_host() -> str:
    """Where generation actually happens, as a host name."""
    from urllib.parse import urlparse

    if settings.llm_backend == "mlx":
        return "in-process"
    url = (settings.openai_base_url if settings.llm_backend == "openai"
           else settings.llm_base_url)
    return urlparse(url).hostname or "unknown"


def llm_reachable() -> bool:
    """Is the configured inference backend up? (Ollama/OpenAI: a 3s probe;
    MLX: are the weights in the local cache.)"""
    llm_ok = False
    if settings.llm_backend in ("ollama", "openai"):
        import httpx

        # /api/tags is Ollama's; /models is the OpenAI-compatible equivalent.
        probe = (f"{settings.llm_base_url}/api/tags"
                 if settings.llm_backend == "ollama"
                 else f"{settings.openai_base_url}/models")
        headers = ({"Authorization": f"Bearer {settings.openai_api_key}"}
                   if settings.openai_api_key else None)
        try:
            r = httpx.get(probe, timeout=3, headers=headers)
            llm_ok = r.status_code == 200
        except Exception:
            llm_ok = False
    else:
        # MLX runs in-process: "reachable" means the weights exist locally.
        from pathlib import Path

        hub = Path.home() / ".cache" / "huggingface" / "hub"
        repo_dir = "models--" + settings.mlx_model.replace("/", "--")
        llm_ok = (hub / repo_dir).exists()
    return llm_ok


def _loaded_models() -> list[dict]:
    """What Ollama currently holds in memory (name, size, expiry)."""
    if settings.llm_backend != "ollama":
        return []
    import httpx

    try:
        r = httpx.get(f"{settings.llm_base_url}/api/ps", timeout=2)
        return [{"name": m.get("name"), "size": m.get("size"),
                 "expires_at": m.get("expires_at")}
                for m in r.json().get("models", [])]
    except Exception:
        return []


def _memory() -> dict | None:
    """Swap use is the early warning on a 16 GB machine: once it fills, an
    /ask that normally takes 10s can take 20 minutes."""
    import subprocess

    try:
        out = subprocess.run(["sysctl", "-n", "vm.swapusage"],
                             capture_output=True, text=True, timeout=2).stdout
        parts = dict(p.split(" = ") for p in out.strip().split("  ")
                     if " = " in p)
        total = float(parts["total"].rstrip("M"))
        used = float(parts["used"].rstrip("M"))
        return {"swap_total_mb": total, "swap_used_mb": used}
    except Exception:
        return None


@router.get("/system")
def system_info():
    llm_ok = llm_reachable()

    try:
        from app.pipeline.embed import _collection

        chunks_indexed = _collection().count()
    except Exception:
        chunks_indexed = None

    model = {"ollama": settings.llm_model,
             "mlx": settings.mlx_model,
             "openai": settings.openai_model or settings.llm_model}.get(
                 settings.llm_backend, settings.llm_model)

    host = _inference_host()
    return {
        "llm_backend": settings.llm_backend,
        "llm_model": model,
        "llm_reachable": llm_ok,
        "inference_host": host,
        "adapter": settings.mlx_adapter_path,
        "embed_model": settings.embed_model,
        "reranker_model": settings.reranker_model or None,
        "chunks_indexed": chunks_indexed,
        "loaded_models": _loaded_models(),
        "memory": _memory(),
        "ocr_languages": settings.ocr_languages,
        "documents": store.stats(),
        "taxonomy": {
            "departments": settings.departments,
            "doc_types": settings.doc_types,
        },
        # Computed, never asserted. This screen exists to PROVE the
        # air-gapped claim, so it has to be capable of reporting that the
        # claim is currently false — pointing the openai backend at a remote
        # host is a legitimate deployment, but it is not a local-only one,
        # and a hardcoded `true` here would quietly launder that difference.
        "local_only": host in _LOCAL_HOSTS or host == "in-process",
    }
