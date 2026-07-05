import { useEffect, useState } from "react";
import { api } from "../api";
import DocumentDetail from "./DocumentDetail";
import { Badge, ErrorBox, Spinner } from "./ui";

export default function DocumentsScreen() {
  const [data, setData] = useState(null);
  const [stats, setStats] = useState(null);
  const [dept, setDept] = useState("");
  const [dtype, setDtype] = useState("");
  const [selected, setSelected] = useState(null); // full record
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [dupes, setDupes] = useState(null);
  const [reviewMode, setReviewMode] = useState(false);
  const [reviewQueue, setReviewQueue] = useState(null);

  useEffect(() => {
    api.stats().then(setStats).catch(() => {});
    api
      .duplicates()
      .then((r) => setDupes(r.pairs))
      .catch(() => {});
    api
      .reviewQueue()
      .then((r) => setReviewQueue(r.queue))
      .catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    api
      .documents(dept || null, dtype || null)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [dept, dtype]);

  async function open(docId) {
    try {
      setSelected(await api.document(docId));
    } catch (e) {
      setError(e.message);
    }
  }

  const docsToShow = reviewMode ? (reviewQueue || []) : (data?.documents || []);

  if (selected) {
    return (
      <DocumentDetail
        doc={selected}
        onBack={() => {
          setSelected(null);
          api.reviewQueue().then((r) => setReviewQueue(r.queue)).catch(() => {});
        }}
      />
    );
  }

  return (
    <div>
      <div className="mb-1 flex items-center justify-between gap-3">
        <h2 className="text-2xl font-bold">Processed documents</h2>
        {stats?.total > 0 && (
          <a
            href={`${BASE}/documents/export.csv`}
            download
            className="shrink-0 rounded-lg border border-brand px-3 py-1.5 text-xs font-semibold text-brand hover:bg-brand/5"
          >
            ↓ Export inventory (CSV)
          </a>
        )}
      </div>
      <p className="mb-5 text-sm text-ink/60">
        Everything the pipeline has ingested, with its classification and
        summary.
      </p>

      {stats && stats.total > 0 && (
        <div className="mb-5 grid grid-cols-3 gap-3">
          <div className="rounded-xl border border-ink/10 bg-surface p-4">
            <div className="text-2xl font-bold text-brand">{stats.total}</div>
            <div className="text-xs text-ink/50">documents indexed</div>
          </div>
          <div className="rounded-xl border border-ink/10 bg-surface p-4">
            <div className="text-2xl font-bold text-brand">
              {Object.keys(stats.by_department).length}
            </div>
            <div className="text-xs text-ink/50">departments</div>
          </div>
          <div className="rounded-xl border border-ink/10 bg-surface p-4">
            <div className="text-2xl font-bold text-brand">
              {Object.keys(stats.by_doc_type).length}
            </div>
            <div className="text-xs text-ink/50">document types</div>
          </div>
        </div>
      )}

      {dupes?.length > 0 && (
        <div className="mb-5 rounded-xl border border-accent/40 bg-accent/5 p-4">
          <div className="mb-2 text-sm font-bold uppercase tracking-wide text-ink/70">
            ⚠ Possible duplicates ({dupes.length} pair
            {dupes.length > 1 ? "s" : ""})
          </div>
          <div className="space-y-1.5">
            {dupes.map((p, i) => (
              <div
                key={i}
                className="flex flex-wrap items-center gap-2 text-sm"
              >
                <span className="font-medium">{p.documents[0].filename}</span>
                <span className="text-ink/40">≈</span>
                <span className="font-medium">{p.documents[1].filename}</span>
                <Badge tone="amber">{(p.score * 100).toFixed(0)}% similar</Badge>
              </div>
            ))}
          </div>
          <div className="mt-2 text-xs text-ink/50">
            Exact copies are deduplicated automatically — these are
            near-duplicates (re-scans, revisions) worth a human look.
          </div>
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-2">
        <select
          value={dept}
          onChange={(e) => setDept(e.target.value)}
          className="rounded-lg border border-ink/15 bg-surface px-3 py-2 text-sm"
        >
          <option value="">All departments</option>
          {data?.departments?.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <select
          value={dtype}
          onChange={(e) => setDtype(e.target.value)}
          className="rounded-lg border border-ink/15 bg-surface px-3 py-2 text-sm"
        >
          <option value="">All types</option>
          {data?.doc_types?.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <button
          onClick={() => setReviewMode((v) => !v)}
          className={`rounded-lg border px-3 py-2 text-sm font-semibold ${
            reviewMode
              ? "border-accent bg-accent/10 text-amber-800 dark:text-amber-300"
              : "border-ink/15 bg-surface text-ink/60 hover:border-brand hover:text-brand"
          }`}
          title="Only low-confidence, uncorrected documents"
        >
          {reviewMode ? "✓ Review queue" : "Review queue"}
          {reviewQueue != null && ` (${reviewQueue.length})`}
        </button>
      </div>

      {error && <ErrorBox message={error} />}
      {loading && <Spinner label="loading documents…" />}

      {data && !loading && (
        <div className="overflow-hidden rounded-xl border border-ink/10 bg-surface shadow-sm">
          {docsToShow.length === 0 && (
            <div className="p-8 text-center text-sm text-ink/50">
              {reviewMode
                ? "Review queue is empty — every classification is either confident or already human-checked."
                : "No documents yet — upload one, or run the organizer on a folder."}
            </div>
          )}
          {docsToShow.map((doc) => (
            <button
              key={doc.doc_id}
              onClick={() => open(doc.doc_id)}
              className="flex w-full items-center justify-between gap-4 border-b border-ink/5 px-5 py-3.5 text-left last:border-0 hover:bg-brand/5"
            >
              <div className="min-w-0">
                <div className="truncate text-sm font-semibold">
                  {doc.filename}
                </div>
                <div className="truncate text-xs text-ink/50">
                  {doc.summary || doc.subject || "—"}
                </div>
              </div>
              <div className="flex shrink-0 gap-1.5">
                {doc.kind === "cad" ? (
                  <Badge tone="amber">CAD · catalogued</Badge>
                ) : (
                  <>
                    {reviewMode && doc.confidence != null && (
                      <Badge tone="plain">
                        {(doc.confidence * 100).toFixed(0)}%
                      </Badge>
                    )}
                    {doc.language && doc.language !== "en" && (
                      <Badge tone="plain">{doc.language}</Badge>
                    )}
                    <Badge>{doc.department}</Badge>
                    <Badge tone="amber">{doc.doc_type}</Badge>
                  </>
                )}
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

