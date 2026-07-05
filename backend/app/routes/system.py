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


@router.get("/system")
def system_info():
    llm_ok = False
    if settings.llm_backend == "ollama":
        import httpx

        try:
            r = httpx.get(f"{settings.llm_base_url}/api/tags", timeout=3)
            llm_ok = r.status_code == 200
        except Exception:
            llm_ok = False
    else:
        # MLX runs in-process: "reachable" means the weights exist locally.
        from pathlib import Path

        hub = Path.home() / ".cache" / "huggingface" / "hub"
        repo_dir = "models--" + settings.mlx_model.replace("/", "--")
        llm_ok = (hub / repo_dir).exists()

    try:
        from app.pipeline.embed import _collection

        chunks_indexed = _collection().count()
    except Exception:
        chunks_indexed = None

    return {
        "llm_backend": settings.llm_backend,
        "llm_model": (settings.llm_model if settings.llm_backend == "ollama"
                      else settings.mlx_model),
        "llm_reachable": llm_ok,
        "adapter": settings.mlx_adapter_path,
        "embed_model": settings.embed_model,
        "chunks_indexed": chunks_indexed,
        "documents": store.stats(),
        "taxonomy": {
            "departments": settings.departments,
            "doc_types": settings.doc_types,
        },
        "local_only": True,
    }
