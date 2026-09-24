import { useEffect, useState } from "react";
import { api, BASE } from "../api";
import DocumentDetail from "./DocumentDetail";
import {
  Badge,
  ErrorBox,
  Mono,
  PageHeader,
  SectionCard,
  Spinner,
  StatCard,
} from "./ui";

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
      <PageHeader
        title="Processed documents"
        eyebrow="Archive registry"
        actions={
          stats?.total > 0 && (
            <a
              href={`${BASE}/documents/export.csv`}
              download
              className="rounded-2xl border border-brand px-3 py-2 text-xs font-semibold text-brand hover:bg-brand/5"
            >
              Export inventory (CSV)
            </a>
          )
        }
      >
        Everything the pipeline has ingested, with its classification and
        summary.
      </PageHeader>

      {stats && stats.total > 0 && (
        <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard value={stats.total} label="documents indexed" tone="teal" />
          <StatCard
            value={Object.keys(stats.by_department).length}
            label="departments"
            tone="plain"
          />
          <StatCard
            value={Object.keys(stats.by_doc_type).length}
            label="document types"
            tone="plain"
          />
          <StatCard
            value={reviewQueue?.length ?? 0}
            label="review queue"
            meta="Low-confidence, uncorrected records."
            tone="amber"
          />
        </div>
      )}

      {dupes?.length > 0 && (
        <SectionCard
          title={`Possible duplicates (${dupes.length} pair${dupes.length > 1 ? "s" : ""})`}
          eyebrow="Review signal"
          className="mb-5 border-accent/30 bg-accent/6"
        >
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
        </SectionCard>
      )}

      <SectionCard
        title={reviewMode ? "Review queue filters" : "Filter the registry"}
        eyebrow="Controls"
        description="Focus by department, document type, or review state."
        className="mb-4"
      >
        <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto_auto]">
          <select
            value={dept}
            onChange={(e) => setDept(e.target.value)}
            className="rounded-2xl border border-ink/12 bg-paper/75 px-4 py-3 text-sm"
          >
            <option value="">All departments</option>
            {data?.departments?.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
          <select
            value={dtype}
            onChange={(e) => setDtype(e.target.value)}
            className="rounded-2xl border border-ink/12 bg-paper/75 px-4 py-3 text-sm"
          >
            <option value="">All types</option>
            {data?.doc_types?.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
          <button
            onClick={() => setReviewMode((v) => !v)}
            className={`rounded-2xl border px-4 py-3 text-sm font-semibold ${
              reviewMode
                ? "border-accent bg-accent/10 text-amber-800 dark:text-amber-300"
                : "border-ink/12 bg-paper/70 text-ink/60 hover:border-brand hover:text-brand"
            }`}
            title="Only low-confidence, uncorrected documents"
          >
            {reviewMode ? "Viewing review queue" : "Open review queue"}
            {reviewQueue != null && ` (${reviewQueue.length})`}
          </button>
          <button
            onClick={() => {
              setDept("");
              setDtype("");
              setReviewMode(false);
            }}
            className="rounded-2xl border border-ink/12 bg-paper/70 px-4 py-3 text-sm font-semibold text-ink/56 hover:border-brand hover:text-brand"
          >
            Clear
          </button>
        </div>
      </SectionCard>

      {error && <ErrorBox message={error} />}
      {loading && <Spinner label="loading documents…" />}

      {data && !loading && (
        <SectionCard
          title={reviewMode ? "Human review queue" : "Indexed documents"}
          eyebrow="Results"
          description={
            reviewMode
              ? "These records need a quick human check before you trust the label."
              : `${docsToShow.length} record${docsToShow.length === 1 ? "" : "s"} shown.`
          }
          className="overflow-hidden p-0"
        >
          {docsToShow.length === 0 && (
            <div className="px-8 py-10 text-center text-sm text-ink/50">
              {reviewMode
                ? "Review queue is empty — every classification is either confident or already human-checked."
                : "No documents yet — upload one, or run the organizer on a folder."}
            </div>
          )}
          {docsToShow.map((doc) => (
            <button
              key={doc.doc_id}
              onClick={() => open(doc.doc_id)}
              className="flex w-full flex-col gap-3 border-t border-ink/6 px-5 py-4 text-left first:border-t-0 hover:bg-brand/4 sm:flex-row sm:items-start sm:justify-between"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <div className="truncate text-sm font-semibold sm:text-base">
                    {doc.filename}
                  </div>
                  {doc.date && <Badge tone="plain">{doc.date}</Badge>}
                </div>
                <div className="mt-2 line-clamp-2 text-sm leading-6 text-ink/56">
                  {doc.summary || doc.subject || "No summary available yet."}
                </div>
              </div>
              <div className="flex shrink-0 flex-wrap items-center justify-end gap-1.5 sm:max-w-[22rem]">
                {doc.kind === "cad" ? (
                  <Badge tone="amber">CAD catalogued</Badge>
                ) : (
                  <>
                    {reviewMode && doc.confidence != null && (
                      <Badge tone="plain">
                        confidence {(doc.confidence * 100).toFixed(0)}%
                      </Badge>
                    )}
                    {doc.language && doc.language !== "en" && (
                      <Badge tone="plain">{doc.language}</Badge>
                    )}
                    <Badge>{doc.department}</Badge>
                    <Badge tone="amber">{doc.doc_type}</Badge>
                  </>
                )}
                <div className="pl-1 text-xs font-semibold uppercase tracking-[0.18em] text-brand">
                  Open
                </div>
              </div>
            </button>
          ))}
        </SectionCard>
      )}
    </div>
  );
}
