import { useMemo, useState } from "react";
import { downloadFile } from "../api";
import { fmtMs, useActivity } from "../activityState";
import { LogConsole, PipelineSteps } from "./activityUi";
import { ErrorBox, PageHeader, SectionCard, StatStrip } from "./ui";

const SOURCE_LABEL = {
  inbox: "Inbox",
  organize: "Organize",
};

function median(xs) {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
}

export default function ActivityScreen() {
  const activity = useActivity();
  const [error, setError] = useState(null);
  const [showAll, setShowAll] = useState(false);

  const jobs = useMemo(() => activity?.jobs || [], [activity?.jobs]);
  const events = useMemo(() => activity?.events || [], [activity?.events]);

  const filenames = useMemo(() => {
    const m = {};
    for (const j of jobs) m[j.doc_id] = j.filename;
    return m;
  }, [jobs]);

  const processed = jobs.filter((j) => j.status === "ready" && !j.reused);
  const failed = jobs.filter((j) => j.status === "error");
  const typical = median(
    jobs.filter((j) => j.usable_ms && !j.reused).map((j) => j.usable_ms)
  );
  const typicalFull = median(processed.map((j) => j.elapsed_ms));
  const warnings = events.filter((e) => e.level === "warning" || e.level === "error").length;
  const visibleJobs = showAll ? jobs : jobs.slice(0, 6);

  if (!activity) return null;

  return (
    <div>
      <PageHeader
        title="Activity"
        actions={
          <button
            className="btn btn-quiet btn-sm"
            onClick={() =>
              downloadFile("/activity/logfile", "kmrl.log").catch((e) =>
                setError(e.message)
              )
            }
          >
            Download log file
          </button>
        }
      >
        What the system is doing right now: every document in the pipeline,
        stage by stage, and a live log of conversions, model calls, searches
        and errors. It updates as it happens.
      </PageHeader>

      {error && <ErrorBox message={error} />}

      <StatStrip
        className="mb-6"
        items={[
          {
            value: (
              <span className="inline-flex items-center gap-2.5">
                <span
                  className="live-dot"
                  data-off={!activity.connected}
                  data-busy={activity.busy}
                />
                {activity.active}
              </span>
            ),
            label: "In the pipeline",
            meta: !activity.connected
              ? "Reconnecting…"
              : activity.busy
                ? "Working"
                : "Idle",
          },
          { value: processed.length, label: "Processed since start" },
          {
            value: typical ? fmtMs(typical) : "–",
            label: "Typical time to searchable",
            meta: typicalFull
              ? `summary done by ${fmtMs(typicalFull)} (median)`
              : "median",
          },
          {
            value: failed.length + (warnings ? ` / ${warnings}` : ""),
            label: "Failed / warnings",
            tone: failed.length || warnings ? "accent" : undefined,
          },
        ]}
      />

      <SectionCard
        flush
        title="Pipeline"
        description="Uploads, inbox pick-ups and organizer runs. The model works on one thing at a time: classifying new files comes first, summaries fill in after."
        actions={
          jobs.length > 6 && (
            <button className="btn btn-quiet btn-sm" onClick={() => setShowAll(!showAll)}>
              {showAll ? "Show recent" : `Show all ${jobs.length}`}
            </button>
          )
        }
      >
        {jobs.length === 0 && (
          <div className="px-6 py-8 text-sm text-ink/45">
            Nothing has gone through the pipeline since the server started.
          </div>
        )}
        <ul className="divide-y divide-line">
          {visibleJobs.map((j) => (
            <li
              key={j.doc_id + j.started}
              className="grid gap-4 px-5 py-4 sm:px-6 md:grid-cols-[minmax(0,15rem)_1fr] md:items-center"
            >
              <div className="min-w-0">
                <div className="truncate text-sm text-ink/90">{j.filename}</div>
                <div className="mt-0.5 text-[13px] text-ink/45">
                  {SOURCE_LABEL[j.source] || `Upload by ${j.source}`}
                  {" · "}
                  {j.status === "error" ? (
                    <span className="text-danger">failed</span>
                  ) : j.reused ? (
                    "already in archive"
                  ) : j.status === "enriching" ? (
                    <span className="text-accent">
                      searchable in {fmtMs(j.usable_ms)}, writing summary
                    </span>
                  ) : j.status === "ready" ? (
                    j.usable_ms
                      ? `searchable in ${fmtMs(j.usable_ms)}, done in ${fmtMs(j.elapsed_ms)}`
                      : fmtMs(j.elapsed_ms)
                  ) : j.status === "queued" ? (
                    <span className="text-accent">queued #{j.queue_position}</span>
                  ) : (
                    <span className="text-accent">running</span>
                  )}
                </div>
                {j.error && (
                  <div className="mt-1 line-clamp-2 text-xs text-danger/85" title={j.error}>
                    {j.error}
                  </div>
                )}
              </div>
              {j.reused ? (
                <div className="text-[13px] text-ink/40">
                  Same content as a processed document, so its record was reused.
                </div>
              ) : (
                <PipelineSteps job={j} />
              )}
            </li>
          ))}
        </ul>
      </SectionCard>

      <SectionCard flush className="mt-6" title="Live log">
        <LogConsole
          events={events}
          filenames={filenames}
          height="34rem"
          emptyText="No activity yet. Upload a file, run a search or ask a question."
        />
      </SectionCard>
    </div>
  );
}
