"""FastAPI entrypoint for the KMRL document intelligence backend."""
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app import auth
from app.routes import (ask, auth_routes, documents, organize, rti,
                        search, system, upload)

async def _warm_models() -> None:
    """Load the embedder and reranker before the first user request.

    Both are lazy singletons, so without this the *first* search pays their
    load cost: measured on this machine, 16s for bge-small and 11s for the
    cross-encoder — 27s of apparent hang on the first query after startup,
    which in a demo reads as a broken app. Loading them in a worker thread
    at startup moves that cost off the request path; the API answers /health
    normally while it happens.
    """
    from app.pipeline import embed, rank

    def _load():
        embed._embedder()
        if settings.reranker_model:
            rank._cross_encode("warmup", [{"text": "warmup"}])

    try:
        await asyncio.to_thread(_load)
    except Exception as e:
        # a cold first search is a slow app, not a broken one — but a model
        # that cannot load at all (e.g. missing from the offline cache) will
        # fail every search, so say why now rather than per request
        import logging
        logging.getLogger("uvicorn.error").warning("Model warm-up failed: %s", e)


@asynccontextmanager
async def lifespan(app):
    tasks = [asyncio.create_task(_warm_models())]
    if settings.watch_inbox:
        from app.watcher import watch_inbox
        tasks.append(asyncio.create_task(watch_inbox()))
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(title="KMRL Document Intelligence", version="0.3.0",
              lifespan=lifespan)

# Allow the local Vite dev server (5173) and preview server (4173) — any
# localhost port, really; this API is only ever reachable from this machine.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_routes.router)
app.include_router(upload.router, dependencies=[auth.Officer])
app.include_router(search.router, dependencies=[auth.Viewer])
app.include_router(ask.router, dependencies=[auth.Viewer])
app.include_router(documents.router, dependencies=[auth.Viewer])
app.include_router(organize.router, dependencies=[auth.Officer])
app.include_router(rti.router, dependencies=[auth.Officer])
app.include_router(system.router, dependencies=[auth.Viewer])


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
