"""Live activity: log events, pipeline jobs, and a streaming feed of both.

  GET /activity/logs     events after a cursor (polling clients)
  GET /activity/jobs     documents in the pipeline, stage by stage
  GET /activity/stream   Server-Sent Events: `log` and `jobs` messages as
                         they happen, so the UI never has to poll
  GET /activity/logfile  the on-disk log (data/kmrl.log) as a download

Officer and above: the feed names files and quotes search queries.
"""
import asyncio
import json

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse

from app import activity
from app.pipeline import process

router = APIRouter(prefix="/activity", tags=["activity"])


def _jobs_payload() -> dict:
    jobs = activity.jobs()
    return {
        "jobs": jobs,
        "busy": process.WORK_LOCK.locked(),
        "active": sum(1 for j in jobs
                      if j["status"] in ("queued", "running", "enriching")),
    }


@router.get("/logs")
def logs(after: int = Query(0, ge=0), limit: int = Query(500, ge=1, le=3000),
         doc_id: str | None = Query(None)):
    return {"events": activity.events(after, limit, doc_id),
            "last_id": activity.last_event_id()}


@router.get("/jobs")
def jobs():
    return _jobs_payload()


@router.get("/stream")
async def stream(request: Request, after: int = Query(0, ge=0),
                 backlog: int = Query(300, ge=0, le=3000)):
    """SSE feed. Sends recent history first, then live events."""

    async def gen():
        def ev(kind: str, obj) -> str:
            return f"data: {json.dumps({'type': kind, **obj})}\n\n"

        cursor = after
        first = activity.events(cursor, backlog) if backlog else []
        if not backlog:
            cursor = activity.last_event_id()
        if first:
            cursor = first[-1]["id"]
        yield ev("log", {"events": first})
        jobs_seen = activity.jobs_version()
        yield ev("jobs", _jobs_payload())
        idle = 0.0
        while not await request.is_disconnected():
            await asyncio.sleep(0.4)
            idle += 0.4
            new = activity.events(cursor, 500)
            if new:
                cursor = new[-1]["id"]
                yield ev("log", {"events": new})
                idle = 0.0
            # jobs: on every change, and every 2s while something runs so
            # elapsed times keep ticking
            busy = any(j["status"] in ("queued", "running", "enriching")
                       for j in activity.jobs())
            if activity.jobs_version() != jobs_seen or (busy and idle >= 2):
                jobs_seen = activity.jobs_version()
                yield ev("jobs", _jobs_payload())
                idle = 0.0
            elif idle >= 15:
                yield ": keep-alive\n\n"
                idle = 0.0

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


@router.get("/logfile")
def logfile():
    path = activity.log_path()
    if not path.exists():
        raise HTTPException(status_code=404, detail="no log file yet")
    return FileResponse(path, media_type="text/plain; charset=utf-8",
                        filename="kmrl.log")
