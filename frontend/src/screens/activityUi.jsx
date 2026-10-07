// Pipeline stepper and log console, shared by Upload and Activity.
import { useEffect, useMemo, useRef, useState } from "react";
import { fmtMs, useNow } from "../activityState";

// A document is indexed — searchable, askable — straight after it is read;
// the model then classifies it and writes its summary (backend
// pipeline/process.py).
const STEPS = [
  ["queued", "Queued"],
  ["convert", "Read"],
  ["index", "Searchable"],
  ["classify", "Classify"],
  ["summarize", "Summary"],
];

// One row of stations for a document moving through the pipeline. Finished
// stages show their time; the current one pulses and counts up.
export function PipelineSteps({ job }) {
  const live = ["queued", "running", "enriching"].includes(job.status);
  const now = useNow(live);
  const order = STEPS.map(([id]) => id);
  const currentIdx = order.indexOf(job.stage);
  const lastIdx = lastStartedIdx(job, order);

  return (
    <ol className="pipeline" aria-label={`Progress for ${job.filename}`}>
      {STEPS.map(([id, label], i) => {
        const st = job.stages?.[id];
        let state = "todo";
        if (job.status === "ready") state = st ? "done" : "skip";
        else if (job.status === "error")
          state = i === lastIdx ? "failed" : st ? "done" : "todo";
        else if (st && st.ms != null) state = "done";
        else if (i === currentIdx) state = "active";

        const ms =
          st?.ms != null
            ? st.ms
            : state === "active" && st
              ? (now - st.start) * 1000
              : null;
        return (
          <li key={id} className="pipe-step" data-state={state}>
            <span className="pipe-dot" aria-hidden="true" />
            <span className="pipe-label">{label}</span>
            <span className="pipe-time">
              {state === "skip" ? "–" : ms != null ? fmtMs(ms) : ""}
            </span>
            {st?.note && state === "done" && (
              <span className="pipe-note" title={st.note}>
                {st.note}
              </span>
            )}
          </li>
        );
      })}
    </ol>
  );
}

function lastStartedIdx(job, order) {
  let idx = -1;
  order.forEach((id, i) => {
    if (job.stages?.[id]) idx = i;
  });
  return idx;
}

const LEVELS = ["debug", "info", "warning", "error"];

// Lines actually put in the DOM. The feed keeps 1,500 for filtering; drawing
// all of them on every update (several a second during an upload) is what
// makes a log view stutter.
const RENDER_LIMIT = 400;
const LEVEL_TONE = {
  debug: "text-ink/38",
  info: "text-ink/78",
  warning: "text-accent",
  error: "text-danger",
};

function time(ts) {
  return new Date(ts).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}

// A terminal-style tail of the activity log. `docId` narrows it to one
// document; `compact` drops the toolbar for inline use.
export function LogConsole({
  events,
  docId,
  compact = false,
  height = "24rem",
  emptyText = "Nothing logged yet.",
  filenames = {},
}) {
  const [minLevel, setMinLevel] = useState("info");
  const [source, setSource] = useState("");
  const [text, setText] = useState("");
  const [follow, setFollow] = useState(true);
  const boxRef = useRef(null);

  const sources = useMemo(
    () => [...new Set(events.map((e) => e.source))].sort(),
    [events]
  );

  const shown = useMemo(() => {
    const min = LEVELS.indexOf(minLevel);
    const needle = text.trim().toLowerCase();
    return events.filter(
      (e) =>
        (!docId || e.doc_id === docId) &&
        LEVELS.indexOf(e.level) >= min &&
        (!source || e.source === source) &&
        (!needle ||
          e.message.toLowerCase().includes(needle) ||
          (filenames[e.doc_id] || "").toLowerCase().includes(needle))
    );
  }, [events, docId, minLevel, source, text, filenames]);

  // stick to the bottom while following; scrolling up pauses it
  useEffect(() => {
    const el = boxRef.current;
    if (el && follow) el.scrollTop = el.scrollHeight;
  }, [shown, follow]);

  function onScroll() {
    const el = boxRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 24;
    if (atBottom !== follow) setFollow(atBottom);
  }

  return (
    <div className="flex min-w-0 flex-col">
      {!compact && (
        <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-2.5 sm:px-5">
          <div
            role="radiogroup"
            aria-label="Minimum level"
            className="inline-flex rounded-lg border border-line p-0.5"
          >
            {[
              ["debug", "All"],
              ["info", "Info"],
              ["warning", "Warnings"],
              ["error", "Errors"],
            ].map(([lvl, label]) => (
              <button
                key={lvl}
                role="radio"
                aria-checked={minLevel === lvl}
                onClick={() => setMinLevel(lvl)}
                className={`rounded-md px-2.5 py-1 text-xs transition-colors ${
                  minLevel === lvl ? "bg-raised text-ink" : "text-ink/50 hover:text-ink"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          <select
            value={source}
            onChange={(e) => setSource(e.target.value)}
            aria-label="Component"
            className="field w-auto py-1.5 text-xs"
          >
            <option value="">All components</option>
            {sources.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Filter text or file name"
            aria-label="Filter log"
            className="field min-w-0 flex-1 py-1.5 text-xs sm:max-w-60"
          />
          <span className="ml-auto text-xs text-ink/40 tabular-nums">
            {shown.length} line{shown.length === 1 ? "" : "s"}
          </span>
        </div>
      )}
      <div className="relative">
        <div
          ref={boxRef}
          onScroll={onScroll}
          role="log"
          aria-live="polite"
          className="logbox"
          style={{ maxHeight: height, minHeight: compact ? undefined : "12rem" }}
        >
          {shown.length === 0 && (
            <div className="px-1 py-2 text-ink/38">{emptyText}</div>
          )}
          {shown.length > RENDER_LIMIT && (
            <div className="px-1 pb-2 text-ink/38">
              {shown.length - RENDER_LIMIT} earlier lines hidden. Filter, or
              download the log file for the full history.
            </div>
          )}
          {shown.slice(-RENDER_LIMIT).map((e) => (
            <div key={e.id} className={`logline ${LEVEL_TONE[e.level] || ""}`}>
              <span className="text-ink/32">{time(e.ts)}</span>
              <span className="logsrc">{e.source}</span>
              <span className="min-w-0 break-words">
                {!docId &&
                  e.doc_id &&
                  filenames[e.doc_id] &&
                  !e.message.includes(filenames[e.doc_id]) && (
                  <span className="text-brand/80">{filenames[e.doc_id]} · </span>
                )}
                {e.message}
                {e.detail && e.level === "error" && (
                  <span className="block text-danger/70">{e.detail}</span>
                )}
              </span>
            </div>
          ))}
        </div>
        {!follow && shown.length > 0 && (
          <button
            onClick={() => setFollow(true)}
            className="btn btn-quiet btn-sm absolute right-3 bottom-3 bg-surface"
          >
            Jump to latest
          </button>
        )}
      </div>
    </div>
  );
}
