import { useEffect, useState } from "react";
import { api, BASE } from "../api";
import { ErrorBox, PageHeader, SectionCard, Spinner, StatStrip } from "./ui";

// Horizontal bar list: one series in jade, sorted by value, each bar
// direct-labeled with name + count so the chart doubles as its own table.
function BarList({ title, data }) {
  const entries = Object.entries(data || {}).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <SectionCard title={title}>
      {entries.length === 0 && (
        <div className="text-sm text-ink/40">Nothing indexed yet.</div>
      )}
      <ul className="space-y-2.5">
        {entries.map(([name, count]) => (
          <li
            key={name}
            title={`${name}: ${count} document${count === 1 ? "" : "s"}`}
            className="group grid grid-cols-[8rem_1fr_2rem] items-center gap-3"
          >
            <span className="truncate text-[13px] text-ink/65 group-hover:text-ink">
              {name}
            </span>
            <span className="h-2 rounded-full bg-ink/5">
              <span
                className="block h-full rounded-full bg-brand/70 transition-colors group-hover:bg-brand"
                style={{ width: `${(count / max) * 100}%` }}
              />
            </span>
            <span className="text-right text-[13px] tabular-nums text-ink/80">
              {count}
            </span>
          </li>
        ))}
      </ul>
    </SectionCard>
  );
}

// Vertical month columns; count above each, month below.
function Timeline({ data }) {
  const entries = Object.entries(data || {});
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <SectionCard title="Documents processed per month">
      {entries.length === 0 && (
        <div className="text-sm text-ink/40">Nothing indexed yet.</div>
      )}
      <div className="flex items-end gap-3 border-b border-line" style={{ height: "10rem" }}>
        {entries.map(([month, count]) => (
          <div
            key={month}
            title={`${month}: ${count} document${count === 1 ? "" : "s"}`}
            className="group flex h-full flex-1 flex-col items-center justify-end gap-1.5"
          >
            <span className="text-[11px] tabular-nums text-ink/45 group-hover:text-ink">
              {count}
            </span>
            <span
              className="w-full max-w-9 rounded-t bg-brand/70 group-hover:bg-brand"
              style={{ height: `${(count / max) * 100}%`, minHeight: 3 }}
            />
          </div>
        ))}
      </div>
      <div className="mt-2 flex gap-3">
        {entries.map(([month]) => (
          <span key={month} className="flex-1 text-center text-[11px] text-ink/40">
            {month}
          </span>
        ))}
      </div>
    </SectionCard>
  );
}

function ActionsFeed() {
  const [actions, setActions] = useState(null);
  const [upcoming, setUpcoming] = useState(0);
  useEffect(() => {
    api
      .actions()
      .then((r) => {
        setActions(r.actions);
        setUpcoming(r.upcoming ?? r.actions.length);
      })
      .catch(() => setActions([]));
  }, []);
  if (!actions?.length) return null;
  const passed = actions.filter((a) => a.passed).length;
  return (
    <section className="mb-6 rounded-[14px] border border-accent/25 bg-accent/[0.04]">
      <div className="flex items-baseline justify-between gap-4 border-b border-accent/15 px-5 py-4 sm:px-6">
        <h3 className="text-[15px] font-semibold text-accent">
          Deadlines found in documents
        </h3>
        <span className="text-[13px] text-ink/45">
          {upcoming} coming up{passed ? ` · ${passed} already passed` : ""}
        </span>
      </div>
      <ul className="divide-y divide-line">
        {actions.slice(0, 8).map((a, i) => (
          <li
            key={i}
            className="grid gap-1 px-5 py-3 text-sm sm:grid-cols-[7rem_1fr_auto] sm:gap-4 sm:px-6"
          >
            <span className={`tabular-nums ${a.passed ? "text-ink/40" : "text-accent"}`}>
              {a.date || "No date"}
            </span>
            <span className={`min-w-0 ${a.passed ? "text-ink/45" : "text-ink/80"}`}>
              {a.what}
              {a.passed && <span className="ml-2 text-xs text-ink/40">passed</span>}
            </span>
            <span className="truncate text-xs text-ink/40 sm:max-w-[14rem] sm:text-right">
              {a.filename}
            </span>
          </li>
        ))}
      </ul>
      {actions.length > 8 && (
        <div className="border-t border-line px-5 py-3 text-xs text-ink/45 sm:px-6">
          {actions.length - 8} more in the calendar export
        </div>
      )}
    </section>
  );
}

export default function InsightsScreen() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.stats().then(setStats).catch((e) => setError(e.message));
  }, []);

  if (error) return <ErrorBox message={error} />;
  if (!stats) return <Spinner label="Reading archive statistics…" />;

  return (
    <div>
      <PageHeader
        title="Insights"
        actions={
          <>
            <a
              href={`${BASE}/documents/actions.ics`}
              download
              className="btn btn-quiet btn-sm"
              title="Import extracted deadlines into Outlook or Google Calendar"
            >
              Deadlines (.ics)
            </a>
            <a
              href={`${BASE}/documents/digest.md`}
              download
              className="btn btn-quiet btn-sm"
              title="Markdown digest of the last 7 days, per department"
            >
              Weekly digest
            </a>
            {stats.corrected > 0 && (
              <a
                href={`${BASE}/documents/corrections/export.jsonl`}
                download
                className="btn btn-quiet btn-sm"
              >
                Corrections (JSONL)
              </a>
            )}
          </>
        }
      >
        What the archive holds, how sure the classifier was, and where a person
        should look first.
      </PageHeader>

      <StatStrip
        className="mb-6"
        items={[
          { value: stats.total, label: "Documents indexed" },
          {
            value:
              stats.avg_confidence != null
                ? `${(stats.avg_confidence * 100).toFixed(0)}%`
                : "–",
            label: "Average confidence",
          },
          {
            value: stats.low_confidence,
            label: "Low confidence",
            meta: "Below 70%, worth a look",
            tone: stats.low_confidence ? "accent" : undefined,
          },
          {
            value: stats.corrected,
            label: "Labels corrected",
            meta: "By a person",
          },
        ]}
      />

      <ActionsFeed />

      <div className="mb-6 grid gap-6 md:grid-cols-2">
        <BarList title="By department" data={stats.by_department} />
        <BarList title="By document type" data={stats.by_doc_type} />
      </div>

      <Timeline data={stats.by_month} />
    </div>
  );
}
