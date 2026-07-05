"""FastAPI entrypoint for the KMRL document intelligence backend."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes import ask, documents, organize, search, system, upload

app = FastAPI(title="KMRL Document Intelligence", version="0.2.0")

# Allow the local Vite dev server (5173) and preview server (4173) — any
# localhost port, really; this API is only ever reachable from this machine.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router)
app.include_router(search.router)
app.include_router(ask.router)
app.include_router(documents.router)
app.include_router(organize.router)
app.include_router(system.router)


@app.get("/")
def root():
    return {
        "name": "KMRL Document Intelligence",
        "model": settings.llm_model,
        "endpoints": ["/upload", "/search", "/ask", "/documents",
                      "/organize/plan", "/organize/apply",
                      "/system", "/health", "/docs"],
    }


@app.get("/health")
def health():
    """Report whether the local LLM is reachable."""
    import httpx

    try:
        r = httpx.get(f"{settings.llm_base_url}/api/tags", timeout=3)
        llm_ok = r.status_code == 200
    except Exception:
        llm_ok = False
    return {"status": "ok", "llm_reachable": llm_ok, "model": settings.llm_model}
