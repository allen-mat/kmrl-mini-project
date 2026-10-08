"""Calendar endpoints: one deadline or all of them as .ics, the per-user
subscription feed for Apple Calendar, and the links the UI shows."""
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app import auth, calendar
from app.config import settings

router = APIRouter(prefix="/calendar", tags=["calendar"])
public = APIRouter(prefix="/calendar", tags=["calendar"])   # key-checked

_ICS = "text/calendar; charset=utf-8"


def _file(body: str, filename: str) -> Response:
    return Response(content=body, media_type=_ICS, headers={
        "Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/deadlines.ics")
def all_deadlines(scope: str = Query("upcoming", pattern="^(upcoming|all)$")):
    """Every deadline (default: today onward) as one importable file."""
    return _file(calendar.ics(calendar.deadlines(scope)),
                 "kmrl_deadlines.ics")


@router.get("/event.ics")
def one_event(doc_id: str, n: int = Query(..., ge=0)):
    """A single deadline — on a Mac, opening it adds it to Calendar."""
    item = calendar.one(doc_id, n)
    if item is None:
        raise HTTPException(status_code=404, detail="deadline not found")
    return _file(calendar.ics([item]), f"deadline_{item['date']}.ics")


@router.get("/links")
def links(user: dict = auth.Viewer):
    """What the UI needs: the subscription key, and whether the Google
    Calendar button is allowed in this deployment."""
    return {"feed_key": calendar.feed_key(user["username"]),
            "google": settings.calendar_google}


@public.get("/feed.ics")
def feed(key: str = Query(..., min_length=10)):
    """Subscription feed: today onward plus the last 30 days, re-read hourly
    by the calendar app. Authenticated by the per-user key in the URL."""
    if calendar.user_for_key(key) is None:
        raise HTTPException(status_code=403, detail="invalid calendar key")
    from datetime import date, timedelta

    since = (date.today() - timedelta(days=30)).isoformat()
    items = [d for d in calendar.deadlines() if d["date"] >= since]
    return Response(content=calendar.ics(items, feed=True), media_type=_ICS)
