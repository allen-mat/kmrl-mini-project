import { useEffect, useState } from "react";
import { api, BASE } from "../api";
import { ErrorBox, Spinner } from "./ui";

function StatTile({ value, label, sub }) {
  return (
    <div className="rounded-xl border border-ink/10 bg-surface p-4">
      <div className="text-2xl font-bold text-brand">{value}</div>
      <div className="text-xs text-ink/50">{label}</div>
      {sub && <div className="mt-0.5 text-[11px] text-ink/40">{sub}</div>}
    </div>
  );
}

// Horizontal bar list: one series (brand hue), sorted by value, each bar
// direct-labeled with name + count so the chart doubles as its own table.
function BarList({ title, data, hoverNoun }) {
  const entries = Object.entries(data || {}).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <div className="rounded-xl border border-ink/10 bg-surface p-5">
      <h3 className="mb-3 text-sm font-bold uppercase tracking-wide text-ink/70">
        {title}
      </h3>
      {entries.length === 0 && (
        <div className="text-sm text-ink/40">No data yet.</div>
      )}
      <div className="space-y-2">
        {entries.map(([name, count]) => (
          <div
            key={name}
            title={`${name}: ${count} ${hoverNoun}`}
            className="group grid grid-cols-[7rem_1fr_2rem] items-center gap-2"
          >
            <div className="truncate text-xs text-ink/70">{name}</div>
            <div className="h-4 rounded-r bg-ink/5">
              <div
                className="h-4 rounded-r bg-brand/80 transition-colors group-hover:bg-brand"
                style={{ width: `${(count / max) * 100}%` }}
              />
            </div>
            <div className="text-right text-xs font-semibold text-ink/80">
              {count}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// Vertical month columns; labels under each column, count above on hover.
function Timeline({ data }) {
  const entries = Object.entries(data || {});
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <div className="rounded-xl border border-ink/10 bg-surface p-5">
      <h3 className="mb-3 text-sm font-bold uppercase tracking-wide text-ink/70">
        Documents processed per month
      </h3>
      {entries.length === 0 && (
        <div className="text-sm text-ink/40">No data yet.</div>
      )}
      <div className="flex items-end gap-2" style={{ height: "9rem" }}>
        {entries.map(([month, count]) => (
          <div
            key={month}
            title={`${month}: ${count} document(s)`}
            className="group flex h-full flex-1 flex-col items-center justify-end gap-1"
          >
            <div className="text-[10px] font-semibold text-ink/0 group-hover:text-ink/70">
              {count}
            </div>
            <div
              className="w-full max-w-10 rounded-t bg-brand/80 group-hover:bg-brand"
              style={{ height: `${(count / max) * 100}%`, minHeight: 3 }}
            />
            <div className="text-[10px] text-ink/50">{month}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

function ActionsFeed() {
  const [actions, setActions] = useState(null);
  useEffect(() => {
    api.actions().then((r) => setActions(r.actions)).catch(() => setActions([]));
  }, []);
  if (!actions?.length) return null;
  return (
    <div className="mb-5 rounded-xl border border-accent/40 bg-accent/5 p-5">
      <h3 className="mb-3 text-sm font-bold uppercase tracking-wide text-ink/70">
        ⏰ Needs attention — deadlines found in documents
      </h3>
      <div className="space-y-1.5">
        {actions.slice(0, 8).map((a, i) => (
          <div key={i} className="flex items-baseline gap-2 text-sm">
            <span className="shrink-0 font-semibold text-amber-700 dark:text-amber-300">
              {a.date || "no date"}
            </span>
            <span className="min-w-0 truncate text-ink/80">{a.what}</span>
            <span className="ml-auto shrink-0 text-xs text-ink/40">
              {a.filename}
            </span>
          </div>
        ))}
        {actions.length > 8 && (
          <div className="text-xs text-ink/40">
            +{actions.length - 8} more
          </div>
        )}
      </div>
    </div>
  );
}

export default function InsightsScreen() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.stats().then(setStats).catch((e) => setError(e.message));
  }, []);

  if (error) return <ErrorBox message={error} />;
  if (!stats) return <Spinner label="crunching archive statistics…" />;

  return (
    <div>
      <div className="mb-1 flex items-center justify-between gap-3">
        <h2 className="text-2xl font-bold">Archive insights</h2>
        <div className="flex shrink-0 gap-2">
        <a
          href={`${BASE}/documents/actions.ics`}
          download
          className="rounded-lg border border-ink/15 px-3 py-1.5 text-xs font-semibold text-ink/60 hover:border-brand hover:text-brand"
          title="Import extracted deadlines into Outlook / Google Calendar"
        >
          📅 Calendar (.ics)
        </a>
        <a
          href={`${BASE}/documents/digest.md`}
          download
          className="rounded-lg border border-ink/15 px-3 py-1.5 text-xs font-semibold text-ink/60 hover:border-brand hover:text-brand"
          title="Markdown digest of the last 7 days per department"
        >
          🗞 Weekly digest
        </a>
        {stats.corrected > 0 && (
          <a
            href={`${BASE}/documents/corrections/export.jsonl`}
            download
            className="shrink-0 rounded-lg border border-brand px-3 py-1.5 text-xs font-semibold text-brand hover:bg-brand/5"
          >
            ↓ Corrections (JSONL)
          </a>
        )}
        </div>
      </div>
      <p className="mb-5 text-sm text-ink/60">
        What's in the archive, how confident the classifier was, and where a
        human should look first.
      </p>

      <div className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatTile value={stats.total} label="documents indexed" />
        <StatTile
          value={
            stats.avg_confidence != null
              ? `${(stats.avg_confidence * 100).toFixed(0)}%`
              : "—"
          }
          label="avg classifier confidence"
        />
        <StatTile
          value={stats.low_confidence}
          label="low-confidence docs"
          sub="< 70% — worth a human look"
        />
        <StatTile
          value={stats.corrected}
          label="labels corrected"
          sub="human-in-the-loop fixes"
        />
      </div>

      <ActionsFeed />

      <div className="mb-5 grid gap-5 md:grid-cols-2">
        <BarList
          title="By department"
          data={stats.by_department}
          hoverNoun="document(s)"
        />
        <BarList
          title="By document type"
          data={stats.by_doc_type}
          hoverNoun="document(s)"
        />
      </div>

      <Timeline data={stats.by_month} />
    </div>
  );
}
