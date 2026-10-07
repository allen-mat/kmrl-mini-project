import { useEffect, useState } from "react";
import { api, BASE } from "../api";
import DocumentDetail from "./DocumentDetail";
import { Badge, ErrorBox, PageHeader, Spinner, StatStrip } from "./ui";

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
        title="Documents"
        actions={
          stats?.total > 0 && (
            <a
              href={`${BASE}/documents/export.csv`}
              download
              className="btn btn-quiet btn-sm"
            >
              Export inventory (CSV)
            </a>
          )
        }
      >
        Every record the pipeline has processed, with its department, type
        and summary. Open one to see what was extracted from it.
      </PageHeader>

      {stats && stats.total > 0 && (
        <StatStrip
          className="mb-6"
          items={[
            { value: stats.total, label: "Documents indexed" },
            {
              value: Object.keys(stats.by_department).length,
              label: "Departments",
            },
            {
              value: Object.keys(stats.by_doc_type).length,
              label: "Document types",
            },
            {
              value: reviewQueue?.length ?? 0,
              label: "Need review",
              tone: reviewQueue?.length ? "accent" : undefined,
            },
          ]}
        />
      )}

      {dupes?.length > 0 && (
        <div className="mb-6 rounded-xl border border-accent/25 bg-accent/5 px-5 py-4">
          <div className="text-sm font-medium text-accent">
            {dupes.length} possible duplicate{dupes.length > 1 ? "s" : ""}
          </div>
          <div className="mt-2 space-y-1.5">
            {dupes.map((p, i) => (
              <div key={i} className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                <span className="text-ink/85">{p.documents[0].filename}</span>
                <span className="text-ink/35">and</span>
                <span className="text-ink/85">{p.documents[1].filename}</span>
                <span className="text-xs text-ink/45">
                  {(p.score * 100).toFixed(0)}% similar
                </span>
              </div>
            ))}
          </div>
          <p className="mt-2 text-xs text-ink/45">
            Exact copies are merged automatically. These are near-duplicates,
            such as re-scans or revisions, worth a human look.
          </p>
        </div>
      )}

      <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center">
        <div
          role="tablist"
          aria-label="View"
          className="inline-flex rounded-lg border border-line p-0.5"
        >
          {[
            [false, "All documents"],
            [true, `Needs review${reviewQueue != null ? ` (${reviewQueue.length})` : ""}`],
          ].map(([mode, text]) => (
            <button
              key={String(mode)}
              role="tab"
              aria-selected={reviewMode === mode}
              onClick={() => setReviewMode(mode)}
              className={`rounded-md px-3 py-1.5 text-sm transition-colors ${
                reviewMode === mode
                  ? "bg-raised text-ink"
                  : "text-ink/50 hover:text-ink"
              }`}
            >
              {text}
            </button>
          ))}
        </div>
        <div className="flex flex-1 gap-2 sm:justify-end">
          <select
            value={dept}
            onChange={(e) => setDept(e.target.value)}
            aria-label="Department"
            className="field py-2 sm:w-48"
          >
            <option value="">All departments</option>
            {data?.departments?.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
          <select
            value={dtype}
            onChange={(e) => setDtype(e.target.value)}
            aria-label="Document type"
            className="field py-2 sm:w-44"
          >
            <option value="">All types</option>
            {data?.doc_types?.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
          {(dept || dtype) && (
            <button
              onClick={() => {
                setDept("");
                setDtype("");
              }}
              className="btn btn-quiet btn-sm"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {error && <ErrorBox message={error} />}
      {loading && <Spinner label="Loading documents…" />}

      {data && !loading && (
        <div className="panel overflow-hidden">
          {docsToShow.length === 0 && (
            <div className="px-6 py-12 text-center text-sm text-ink/50">
              {reviewMode
                ? "Nothing needs review. Every label is either confident or already checked by a person."
                : "No documents yet. Upload some, or organize a folder to bring its files in."}
            </div>
          )}
          <ul className="divide-y divide-line">
            {docsToShow.map((doc) => (
              <li key={doc.doc_id}>
                <button
                  onClick={() => open(doc.doc_id)}
                  className="group flex w-full flex-col gap-3 px-5 py-4 text-left transition-colors hover:bg-raised/60 sm:flex-row sm:items-start sm:gap-6 sm:px-6"
                >
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-[15px] font-medium text-ink group-hover:text-brand">
                      {doc.filename}
                    </div>
                    <div className="mt-1 line-clamp-2 max-w-3xl text-sm leading-6 text-ink/50">
                      {doc.summary || doc.subject || "No summary yet."}
                    </div>
                  </div>
                  <div className="flex shrink-0 flex-wrap items-center gap-1.5 sm:max-w-[20rem] sm:justify-end">
                    {doc.kind === "cad" ? (
                      <Badge tone="amber">CAD drawing</Badge>
                    ) : (
                      <>
                        {reviewMode && doc.confidence != null && (
                          <Badge tone="amber">
                            {(doc.confidence * 100).toFixed(0)}% confident
                          </Badge>
                        )}
                        {doc.language && doc.language !== "en" && (
                          <Badge tone="plain">{doc.language}</Badge>
                        )}
                        {doc.department ? (
                          <>
                            <Badge>{doc.department}</Badge>
                            <Badge tone="plain">{doc.doc_type}</Badge>
                          </>
                        ) : (
                          <span className="text-xs text-accent">Classifying…</span>
                        )}
                      </>
                    )}
                    {doc.date && (
                      <span className="w-full text-xs text-ink/40 sm:text-right">
                        {doc.date}
                      </span>
                    )}
                  </div>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
