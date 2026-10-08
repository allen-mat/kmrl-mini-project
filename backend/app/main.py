"""FastAPI entrypoint for the KMRL document intelligence backend."""
import asyncio
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app import activity, auth, store
from app.routes import (activity as activity_routes, ask, auth_routes,
                        calendar as calendar_routes, document_actions,
                        documents, organize, rti, search, system, upload)

log = activity.get_logger("system")

async def _warm_models() -> None:
    """Load the embedder and reranker before the first user request.

    Both are lazy singletons, so without this the *first* search pays their
    load cost: measured on this machine, 16s for bge-small and 11s for the
    cross-encoder — 27s of apparent hang on the first query after startup,
    which in a demo reads as a broken app. Loading them in a worker thread
    at startup moves that cost off the request path; the API answers /health
    normally while it happens.
    """
    from app.pipeline import convert, embed, rank

    def _search_models():
        embed._embedder()
        if settings.reranker_model:
            rank._cross_encode("warmup", [{"text": "warmup"}])

    # Then the upload path: Docling's layout models (~4s) and the LLM
    # itself (~5s to page a 7-8B model into memory). Without this the first
    # upload of a session pays both on top of its own processing.
    steps = [("search models", _search_models)]
    if settings.warm_pipeline:
        steps += [("document converter", convert._docling),
                  ("local LLM", _warm_llm)]
    for name, fn in steps:
        t0 = time.perf_counter()
        try:
            await asyncio.to_thread(fn)
            log.info("Warm-up: %s ready (%.1fs)", name,
                     time.perf_counter() - t0)
        except Exception as e:
            # a cold first request is a slow app, not a broken one — but a
            # model that cannot load at all (e.g. missing from the offline
            # cache) will fail every request, so say why now
            log.warning("Warm-up: %s failed — %s", name, e)


def _warm_llm() -> None:
    """Load the model into Ollama's memory without generating anything."""
    if settings.llm_backend != "ollama":
        return
    import httpx

    httpx.post(f"{settings.llm_base_url}/api/generate",
               json={"model": settings.llm_model,
                     "keep_alive": settings.llm_keep_alive},
               timeout=120).raise_for_status()


@asynccontextmanager
async def lifespan(app):
    log.info("Docket backend starting — LLM %s via %s, embedder %s",
             _model_name(), settings.llm_backend, settings.embed_model)
    stale = store.fail_interrupted()
    if stale:
        log.warning("%d upload(s) were interrupted by the last shutdown — "
                    "marked failed; upload them again", stale)
    tasks = [asyncio.create_task(_warm_models())]
    if settings.memory_watchdog:
        from app import memory
        await asyncio.to_thread(memory.start)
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

@app.middleware("http")
async def _log_requests(request: Request, call_next):
    """Log failures and slow requests; routine fast reads stay quiet."""
    t0 = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("%s %s crashed", request.method, request.url.path)
        raise
    ms = (time.perf_counter() - t0) * 1000
    path = request.url.path
    if not path.startswith("/activity") and (
            response.status_code >= 500
            or (response.status_code >= 400 and response.status_code != 401)
            or ms > 3000):
        level = "error" if response.status_code >= 500 else (
            "warning" if response.status_code >= 400 else "info")
        getattr(log, level)("%s %s → %d in %.0f ms", request.method, path,
                            response.status_code, ms, extra={"ms": ms})
    return response


app.include_router(auth_routes.router)
app.include_router(activity_routes.router, dependencies=[auth.Officer])
app.include_router(upload.router, dependencies=[auth.Officer])
app.include_router(search.router, dependencies=[auth.Viewer])
app.include_router(ask.router, dependencies=[auth.Viewer])
app.include_router(document_actions.router, dependencies=[auth.Viewer])
app.include_router(documents.router, dependencies=[auth.Viewer])
app.include_router(organize.router, dependencies=[auth.Officer])
app.include_router(rti.router, dependencies=[auth.Officer])
app.include_router(system.router, dependencies=[auth.Viewer])
app.include_router(calendar_routes.router, dependencies=[auth.Viewer])
app.include_router(calendar_routes.public)       # checks its own feed key


@app.get("/")
def root():
    return {
        "name": "KMRL Document Intelligence",
        "model": settings.llm_model,
        "endpoints": ["/upload", "/search", "/ask", "/documents",
                      "/organize/plan", "/organize/apply",
                      "/system", "/activity/stream", "/health", "/docs"],
    }


def _model_name() -> str:
    return {"mlx": settings.mlx_model,
            "openai": settings.openai_model or settings.llm_model}.get(
                settings.llm_backend, settings.llm_model)


@app.get("/health")
def health():
    """Report whether the configured LLM backend is reachable."""
    from app import memory

    snap = memory.snapshot()
    return {"status": "ok", "llm_reachable": system.llm_reachable(),
            "model": _model_name(), "backend": settings.llm_backend,
            "busy": activity_routes.process.WORK_LOCK.locked(),
            "memory": {k: snap[k] for k in ("pressure", "swapping", "tight",
                                            "ram_available_mb")}}
