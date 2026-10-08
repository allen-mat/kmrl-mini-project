"""Deadlines as calendar events: iCalendar files, a subscription feed, and
the data the UI needs for "Add to Google Calendar".

Three ways a deadline reaches a calendar:
  * one event (.ics) — opened on a Mac it goes straight into Calendar;
  * all deadlines (.ics) — a one-off import into Apple Calendar, Outlook or
    Google Calendar (Settings -> Import);
  * a subscription feed (webcal://) — Apple Calendar re-reads it every hour,
    so new deadlines appear by themselves. Calendar apps can't send a login
    token, so the feed URL carries a per-user key instead (HMAC of the
    username with the app's secret: read-only, deadlines only, and it stops
    working if the secret is rotated). Google can't subscribe to it: its
    servers would have to reach this machine, which is the point of an
    air-gapped archive.

Files follow RFC 5545: CRLF line ends, lines folded at 75 octets, escaped
text, DTSTAMP and a stable UID on every event, all-day DTSTART/DTEND, and a
reminder the day before.
"""
import hashlib
import hmac
import json
from datetime import date, datetime, timedelta, timezone

from app import auth, store

PRODID = "-//KMRL Docket//Deadlines//EN"
CAL_NAME = "KMRL deadlines"


# ---- which deadlines ---------------------------------------------------

def deadlines(scope: str = "all") -> list[dict]:
    """Every extracted deadline with a valid date, soonest first.

    scope "upcoming" keeps today and later. Each item carries `n`, its
    position among its document's deadlines, so one event can be asked for
    by (doc_id, n).
    """
    today = date.today().isoformat()
    out = []
    with store._conn() as c:
        rows = c.execute(
            "SELECT doc_id, filename, department, entities FROM documents "
            "WHERE entities IS NOT NULL AND "
            "(status IS NULL OR status = 'ready') AND COALESCE(hidden, 0) = 0"
        ).fetchall()
    for r in rows:
        dls = json.loads(r["entities"] or "{}").get("deadlines") or []
        for n, d in enumerate(dls):
            when = _iso(d.get("date"))
            if not when or (scope == "upcoming" and when < today):
                continue
            out.append({"doc_id": r["doc_id"], "n": n,
                        "filename": r["filename"],
                        "department": r["department"],
                        "date": when, "what": (d.get("what") or "").strip()})
    return sorted(out, key=lambda d: (d["date"], d["filename"] or ""))


def one(doc_id: str, n: int) -> dict | None:
    return next((d for d in deadlines() if d["doc_id"] == doc_id
                 and d["n"] == n), None)


def _iso(value) -> str | None:
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except (TypeError, ValueError):
        return None


# ---- iCalendar ---------------------------------------------------------

def _escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n"))


def _fold(line: str) -> str:
    """Fold to 75 octets per line (RFC 5545 §3.1), never splitting a UTF-8
    character — Malayalam text is 3 bytes a character."""
    out, cur = [], ""
    for ch in line:
        limit = 75 if not out else 74          # continuation lines start " "
        if len((cur + ch).encode()) > limit:
            out.append(cur)
            cur = ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n ".join(out)


def summary_of(d: dict) -> str:
    return d["what"] or f"Deadline in {d['filename']}"


def details_of(d: dict) -> str:
    dept = f" ({d['department']})" if d.get("department") else ""
    return f"From {d['filename']}{dept}, in the KMRL Docket archive."


def _event(d: dict, stamp: str) -> list[str]:
    start = date.fromisoformat(d["date"])
    uid = hashlib.sha1(f"{d['doc_id']}|{d['n']}|{d['date']}|{d['what']}"
                       .encode()).hexdigest()[:16]
    return [
        "BEGIN:VEVENT",
        f"UID:{uid}@docket.kmrl",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
        f"DTEND;VALUE=DATE:{start + timedelta(days=1):%Y%m%d}",
        f"SUMMARY:{_escape(summary_of(d))}",
        f"DESCRIPTION:{_escape(details_of(d))}",
        "TRANSP:TRANSPARENT",           # a deadline doesn't make you busy
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_escape(summary_of(d))}",
        "TRIGGER:-P1D",
        "END:VALARM",
        "END:VEVENT",
    ]


def ics(items: list[dict], feed: bool = False) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{PRODID}",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             f"X-WR-CALNAME:{CAL_NAME}"]
    if feed:                                     # how often to re-read it
        lines += ["REFRESH-INTERVAL;VALUE=DURATION:PT1H",
                  "X-PUBLISHED-TTL:PT1H"]
    for d in items:
        lines += _event(d, stamp)
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


# ---- subscription key --------------------------------------------------

def feed_key(username: str) -> str:
    sig = hmac.new(auth._secret(), f"calendar-feed|{username}".encode(),
                   hashlib.sha256).hexdigest()[:32]
    return f"{username}.{sig}"


def user_for_key(key: str) -> str | None:
    username, _, _sig = (key or "").rpartition(".")
    if not username or not hmac.compare_digest(key, feed_key(username)):
        return None
    with auth._conn() as c:
        row = c.execute("SELECT 1 FROM users WHERE username = ?",
                        (username,)).fetchone()
    return username if row else None
