// One live connection to /activity/stream, shared by every screen that
// shows pipeline progress or logs (Upload, Activity, the sidebar).
import { useEffect, useState } from "react";
import { readEventStream } from "./api";
import { ActivityContext } from "./activityState";

const MAX_EVENTS = 1500;

const EMPTY = { events: [], jobs: [], busy: false, active: 0, connected: false };

export function ActivityProvider({ enabled, children }) {
  const [state, setState] = useState(EMPTY);

  useEffect(() => {
    if (!enabled) return undefined;
    let ctrl = new AbortController();
    let lastId = 0;
    let retry = 1000;

    // Leaving the page for another site keeps it in Chrome's back/forward
    // cache with this stream still open. Six such pages fill the browser's
    // six connections to the API and the next visit hangs on a blank
    // screen, so the stream closes on pagehide and reopens on return.
    const onHide = () => ctrl.abort();
    const onShow = (e) => {
      if (!e.persisted) return;
      ctrl = new AbortController();
      connect(ctrl);
    };
    window.addEventListener("pagehide", onHide);
    window.addEventListener("pageshow", onShow);

    async function connect(ctrl) {
      while (!ctrl.signal.aborted) {
        try {
          await readEventStream(`/activity/stream?after=${lastId}`, {
            signal: ctrl.signal,
            onMessage: (msg) => {
              retry = 1000;
              if (msg.type === "log") {
                if (msg.events.length)
                  lastId = msg.events[msg.events.length - 1].id;
                setState((s) => ({
                  ...s,
                  connected: true,
                  events: msg.events.length
                    ? [...s.events, ...msg.events].slice(-MAX_EVENTS)
                    : s.events,
                }));
              } else if (msg.type === "jobs") {
                setState((s) => ({
                  ...s,
                  connected: true,
                  jobs: msg.jobs,
                  busy: msg.busy,
                  active: msg.active,
                }));
              }
            },
          });
        } catch (e) {
          if (ctrl.signal.aborted || e.status === 403 || e.status === 401)
            return;
        }
        // stream closed or server restarting: back off and reconnect
        setState((s) => ({ ...s, connected: false }));
        await new Promise((r) => setTimeout(r, retry));
        retry = Math.min(retry * 2, 10000);
      }
    }
    connect(ctrl);
    return () => {
      window.removeEventListener("pagehide", onHide);
      window.removeEventListener("pageshow", onShow);
      ctrl.abort();
    };
  }, [enabled]);

  return (
    <ActivityContext.Provider value={enabled ? state : null}>
      {children}
    </ActivityContext.Provider>
  );
}
