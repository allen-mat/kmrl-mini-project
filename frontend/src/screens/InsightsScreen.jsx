import { useEffect, useState } from "react";
import { CalendarPlus, DownloadSimple, Newspaper } from "@phosphor-icons/react";
import { api, BASE } from "../api";
import { ErrorBox, PageHeader, SectionCard, SkeletonRows, StatStrip, pct } from "./ui";

// Horizontal bars in one colour, sorted by value, each labelled with its
// count so the chart doubles as its own table.
function BarList({ title, data }) {
  const entries = Object.entries(data || {}).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <SectionCard title={title}>
      {entries.length === 0 && <div className="text-sm text-ink/55">Nothing indexed yet.</div>}
      <ul className="space-y-2">
        {entries.map(([name, count]) => (
          <li
            key={name}
            title={`${name}: ${count} document${count === 1 ? "" : "s"}`}
            className="grid grid-cols-[8rem_1fr_2.5rem] items-center gap-3 text-[13px]"
          >
            <span className="truncate">{name}</span>
            <span className="h-2.5">
              <span
                className="block h-full rounded-[3px] bg-brand/85"
                style={{ width: `${(count / max) * 100}%` }}
              />
            </span>
            <span className="text-right tabular-nums">{count}</span>
          </li>
        ))}
      </ul>
    </SectionCard>
  );
}

// Month columns: count above, month below.
function Timeline({ data }) {
  const entries = Object.entries(data || {});
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <SectionCard title="Documents processed per month">
      {entries.length === 0 ? (
        <div className="text-sm text-ink/55">Nothing indexed yet.</div>
      ) : (
        <>
          <div className="flex items-end gap-3 border-b border-line" style={{ height: "9rem" }}>
            {entries.map(([month, count]) => (
              <div
                key={month}
                title={`${month}: ${count} document${count === 1 ? "" : "s"}`}
                className="flex h-full flex-1 flex-col items-center justify-end gap-1"
              >
                <span className="text-[11px] tabular-nums text-ink/60">{count}</span>
                <span
                  className="w-full max-w-9 rounded-t-[3px] bg-brand/85"
                  style={{ height: `${(count / max) * 100}%`, minHeight: 3 }}
                />
              </div>
            ))}
          </div>
          <div className="mt-1.5 flex gap-3">
            {entries.map(([month]) => (
              <span key={month} className="flex-1 text-center text-[11px] text-ink/55">
                {month}
              </span>
            ))}
          </div>
        </>
      )}
    </SectionCard>
  );
}

function Deadlines() {
  const [actions, setActions] = useState(null);
  useEffect(() => {
    api.actions().then((r) => setActions(r.actions)).catch(() => setActions([]));
  }, []);
  if (!actions?.length) return null;
  return (
    <SectionCard
      className="mt-4"
      title="Upcoming deadlines"
      description="Dates and actions found inside documents."
    >
      <ul className="space-y-1.5">
        {actions.slice(0, 8).map((a, i) => (
          <li
            key={i}
            className="grid gap-x-4 gap-y-0.5 rounded-lg bg-accent/10 px-3 py-2.5 text-[13.5px] sm:grid-cols-[7.5rem_minmax(0,1fr)_auto]"
          >
            <span className="font-medium whitespace-nowrap text-accent tabular-nums">
              {a.date || "No date"}
            </span>
            <span className="min-w-0">{a.what}</span>
            <span className="truncate text-[13px] text-ink/60 sm:max-w-[16rem] sm:text-right">
              {a.filename}
            </span>
          </li>
        ))}
      </ul>
      {actions.length > 8 && (
        <p className="mt-2 text-[13px] text-ink/60">
          {actions.length - 8} more in the calendar file.
        </p>
      )}
    </SectionCard>
  );
}

export default function InsightsScreen() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.stats().then(setStats).catch((e) => setError(e.message));
  }, []);

  return (
    <div>
      <PageHeader
        title="Insights"
        actions={
          <>
            <a
              href={`${BASE}/documents/actions.ics`}
              download
              className="btn"
              title="Import the deadlines into Outlook or Google Calendar"
            >
              <CalendarPlus />
              Add to calendar
            </a>
            <a
              href={`${BASE}/documents/digest.md`}
              download
              className="btn"
              title="Summary of the last 7 days, per department"
            >
              <Newspaper />
              Weekly digest
            </a>
            {stats?.corrected > 0 && (
              <a href={`${BASE}/documents/corrections/export.jsonl`} download className="btn">
                <DownloadSimple />
                Corrections
              </a>
            )}
          </>
        }
      >
        What is in the archive, how sure the classifier was, and where someone
        should look first.
      </PageHeader>

      {error && <ErrorBox message={error} />}
      {!stats && !error && <SkeletonRows rows={4} />}

      {stats && (
        <>
          <StatStrip
            items={[
              { value: stats.total, label: "Documents" },
              {
                value: stats.avg_confidence != null ? pct(stats.avg_confidence) : "-",
                label: "Average confidence",
              },
              {
                value: stats.low_confidence,
                label: "Need a human check",
                meta: "Below 70% confidence",
                tone: stats.low_confidence ? "accent" : undefined,
              },
              { value: stats.corrected, label: "Labels corrected" },
            ]}
          />

          <Deadlines />

          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <BarList title="By department" data={stats.by_department} />
            <BarList title="By document type" data={stats.by_doc_type} />
          </div>

          <div className="mt-4">
            <Timeline data={stats.by_month} />
          </div>
        </>
      )}
    </div>
  );
}
