// Shared state for the live activity feed. The provider that fills it lives
// in activity.jsx; screens read it through useActivity().
import { createContext, useContext, useEffect, useState } from "react";

export const ActivityContext = createContext(null);

// null when the user's role can't see activity (viewers)
export const useActivity = () => useContext(ActivityContext);

// Seconds since a unix timestamp, refreshed every second while `live`.
export function useNow(live) {
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => {
    if (!live) return undefined;
    const t = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(t);
  }, [live]);
  return now;
}

export function fmtMs(ms) {
  if (ms == null) return "";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  if (ms < 60000) return `${(ms / 1000).toFixed(1)} s`;
  const m = Math.floor(ms / 60000);
  return `${m}m ${Math.round((ms % 60000) / 1000)}s`;
}
