import { useEffect, useState } from "react";
import { api } from "../api";
import { AddToCalendar, CalendarMenu } from "./calendar";
import { ErrorBox, PageHeader, SectionCard, Spinner, StatStrip, DownloadButton, DocLink } from "./ui";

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

// "in 12 days", "tomorrow", "today" — counted on the calendar digits, so no
// timezone can move a deadline by a day.
function whenLabel(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  const now = new Date();
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  const days = Math.round((Date.UTC(y, m - 1, d) - today) / 86400000);
  if (days === 0) return "today";
  if (days === 1) return "tomorrow";
  if (days > 1) return `in ${days} days`;
  if (days === -1) return "yesterday";
  return `${-days} days ago`;
}

function DeadlineRow({ a }) {
  return (
    <li className="grid gap-1 px-5 py-3 text-sm sm:grid-cols-[7.5rem_minmax(0,1fr)_auto] sm:items-baseline sm:gap-4 sm:px-6">
      <span className={`tabular-nums ${a.passed ? "text-ink/40" : "text-accent"}`}>
        {a.date || "No date"}
        {a.date && (
          <span className="block text-xs text-ink/40">{whenLabel(a.date)}</span>
        )}
      </span>
      <span className="min-w-0">
        <span className={a.passed ? "text-ink/45" : "text-ink/85"}>{a.what}</span>
        <span className="mt-0.5 block truncate text-xs text-ink/40">
          <DocLink id={a.doc_id}>{a.filename}</DocLink>
        </span>
      </span>
      <span className="sm:text-right">
        {!a.passed && a.date && <AddToCalendar deadline={a} align="right" />}
      </span>
    </li>
  );
}

function ActionsFeed() {
  const [actions, setActions] = useState(null);
  const [showPast, setShowPast] = useState(false);
  useEffect(() => {
    api
      .actions()
      .then((r) => setActions(r.actions))
      .catch(() => setActions([]));
  }, []);
  if (!actions?.length) return null;
  const current = actions.filter((a) => !a.passed);
  const past = actions.filter((a) => a.passed);
  const dated = current.filter((a) => a.date).length;
  return (
    <section className="mb-6 rounded-[14px] border border-accent/25 bg-accent/[0.04]">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b border-accent/15 px-5 py-4 sm:px-6">
        <h3 className="text-[15px] font-semibold text-accent">
          Deadlines found in documents
        </h3>
        <span className="text-[13px] text-ink/45">
          {dated} coming up{past.length ? ` · ${past.length} already passed` : ""}
        </span>
      </div>
      {current.length === 0 && (
        <p className="px-5 py-4 text-sm text-ink/50 sm:px-6">Nothing coming up.</p>
      )}
      <ul className="divide-y divide-line">
        {current.map((a) => (
          <DeadlineRow key={`${a.doc_id}-${a.n}`} a={a} />
        ))}
      </ul>
      {past.length > 0 && (
        <>
          <button
            type="button"
            aria-expanded={showPast}
            onClick={() => setShowPast((v) => !v)}
            className="w-full border-t border-line px-5 py-3 text-left text-xs text-ink/50 hover:text-ink sm:px-6"
          >
            {showPast ? "Hide" : "Show"} {past.length} past deadline{past.length === 1 ? "" : "s"}
          </button>
          {showPast && (
            <ul className="divide-y divide-line border-t border-line">
              {past.map((a) => (
                <DeadlineRow key={`${a.doc_id}-${a.n}`} a={a} />
              ))}
            </ul>
          )}
        </>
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
            <CalendarMenu />
            <DownloadButton
              path="/documents/digest.md"
              filename="kmrl_digest.md"
              title="Markdown digest of the last 7 days, per department"
            >
              Weekly digest
            </DownloadButton>
            {stats.corrected > 0 && (
              <DownloadButton
                path="/documents/corrections/export.jsonl"
                filename="kmrl_corrections.jsonl"
              >
                Corrections (JSONL)
              </DownloadButton>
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
