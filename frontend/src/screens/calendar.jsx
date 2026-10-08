import { useEffect, useRef, useState } from "react";
import { api, BASE, downloadFile } from "../api";

// Deadlines into calendars. Google Calendar gets a prefilled "new event"
// page (one click to save, in the person's own account); Apple Calendar gets
// an .ics file, which a Mac opens straight into Calendar, or a webcal://
// subscription that refreshes by itself.

let linksPromise = null;
function useCalendarLinks() {
  const [links, setLinks] = useState(null);
  useEffect(() => {
    linksPromise ??= api.calendarLinks().catch(() => null);
    linksPromise.then(setLinks);
  }, []);
  return links;
}

// "2026-11-01" -> "20261101", and the next day for the exclusive end date.
// Done on the digits, not with Date, so no timezone can shift the day.
function compact(iso) {
  return iso.replaceAll("-", "");
}
function nextDay(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  const t = new Date(Date.UTC(y, m - 1, d + 1));
  return t.toISOString().slice(0, 10);
}

export function googleCalendarUrl(d) {
  const params = new URLSearchParams({
    action: "TEMPLATE",
    text: d.what || `Deadline in ${d.filename}`,
    dates: `${compact(d.date)}/${compact(nextDay(d.date))}`,
    details: `From ${d.filename}${d.department ? ` (${d.department})` : ""}, in the KMRL Docket archive.`,
  });
  return `https://calendar.google.com/calendar/render?${params}`;
}

function useDismiss(open, setOpen) {
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return;
    const onDown = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false);
    const onKey = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open, setOpen]);
  return ref;
}

const itemClass =
  "block w-full rounded-md px-3 py-2 text-left text-sm text-ink/80 hover:bg-raised hover:text-ink focus-visible:bg-raised focus-visible:outline-none";

function Menu({ label, buttonClass, align = "right", children }) {
  const [open, setOpen] = useState(false);
  const ref = useDismiss(open, setOpen);
  return (
    <div ref={ref} className="relative inline-block">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className={buttonClass}
      >
        {label}
      </button>
      {open && (
        <div
          role="menu"
          onClick={(e) => e.target.closest("[data-close]") && setOpen(false)}
          className={`panel absolute z-30 mt-1.5 w-64 p-1.5 shadow-xl ${
            align === "right" ? "right-0" : "left-0"
          }`}
        >
          {children}
        </div>
      )}
    </div>
  );
}

// One deadline: Google Calendar or Apple Calendar.
export function AddToCalendar({ deadline, align = "left" }) {
  const links = useCalendarLinks();
  const [error, setError] = useState(null);
  if (!deadline?.date) return null;
  return (
    <span className="inline-flex items-center gap-2">
      <Menu
        label="Add to calendar"
        buttonClass="text-xs text-brand/90 hover:text-brand"
        align={align}
      >
        {links?.google !== false && (
          <a
            role="menuitem"
            data-close
            href={googleCalendarUrl(deadline)}
            target="_blank"
            rel="noopener noreferrer"
            className={itemClass}
            title="Opens Google Calendar with this deadline filled in; its title and file name go to Google when you save."
          >
            Google Calendar
            <span className="block text-xs text-ink/40">Opens a filled-in event to save</span>
          </a>
        )}
        <button
          type="button"
          role="menuitem"
          data-close
          className={itemClass}
          onClick={() =>
            downloadFile(
              `/calendar/event.ics?doc_id=${encodeURIComponent(deadline.doc_id)}&n=${deadline.n}`,
              `deadline_${deadline.date}.ics`,
            ).catch((e) => setError(e.message))
          }
        >
          Apple Calendar
          <span className="block text-xs text-ink/40">Downloads an .ics file; open it to add</span>
        </button>
      </Menu>
      {error && <span className="text-xs text-danger">Couldn't download</span>}
    </span>
  );
}

// Every deadline: subscribe (Apple Calendar), or download for a one-off
// import (Apple, Outlook, Google).
export function CalendarMenu() {
  const links = useCalendarLinks();
  const [error, setError] = useState(null);
  const webcal =
    links?.feed_key &&
    `${BASE.replace(/^https?:/, "webcal:")}/calendar/feed.ics?key=${encodeURIComponent(links.feed_key)}`;
  const get = (scope) =>
    downloadFile(`/calendar/deadlines.ics?scope=${scope}`, `kmrl_deadlines_${scope}.ics`).catch(
      (e) => setError(e.message),
    );
  return (
    <span className="inline-flex items-center gap-2">
      <Menu label="Add to calendar" buttonClass="btn btn-quiet btn-sm">
        {webcal && (
          <a role="menuitem" data-close href={webcal} className={itemClass}>
            Subscribe in Apple Calendar
            <span className="block text-xs text-ink/40">
              Stays up to date; new deadlines appear within the hour
            </span>
          </a>
        )}
        <button type="button" role="menuitem" data-close className={itemClass} onClick={() => get("upcoming")}>
          Download upcoming (.ics)
          <span className="block text-xs text-ink/40">For Apple Calendar or Outlook</span>
        </button>
        <button type="button" role="menuitem" data-close className={itemClass} onClick={() => get("all")}>
          Download all, including past (.ics)
        </button>
        {links?.google !== false && (
          <p className="border-t border-line px-3 pt-2 pb-1 text-xs leading-5 text-ink/45">
            Google Calendar: download the file, then in Google Calendar open
            Settings → Import & export → Import. Each deadline also has its
            own one-click Google button.
          </p>
        )}
      </Menu>
      {error && <span className="text-xs text-danger">Couldn't download</span>}
    </span>
  );
}
