import { useEffect, useState } from "react";
import { api } from "../api";
import DocumentDetail from "./DocumentDetail";
import { Badge, ErrorBox, PageHeader, Spinner, StatStrip, DownloadButton } from "./ui";

// Set once the app has navigated within itself, so "Back" from a document
// knows there is an in-app page to return to.
let cameFromApp = false;
window.addEventListener("hashchange", () => {
  cameFromApp = true;
});

const OFFICER_ROLES = ["officer", "admin"];

export default function DocumentsScreen({ user }) {
  const canEdit = OFFICER_ROLES.includes(user?.role);
  const [data, setData] = useState(null);
  const [stats, setStats] = useState(null);
  const [dept, setDept] = useState("");
  const [dtype, setDtype] = useState("");
  const [selected, setSelected] = useState(null); // full record
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [dupes, setDupes] = useState(null);
  const [view, setView] = useState("all"); // all | review | removed
  const reviewMode = view === "review";
  const [removed, setRemoved] = useState(null);
  const [notice, setNotice] = useState(null); // {text, undoId}
  const [reviewQueue, setReviewQueue] = useState(null);
  const [filter, setFilter] = useState("");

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
    if (canEdit)
      api
        .removedDocuments()
        .then((r) => setRemoved(r.documents))
        .catch(() => {});
  }, [canEdit]);

  async function reload() {
    const [docs, rem] = await Promise.all([
      api.documents(dept || null, dtype || null),
      canEdit ? api.removedDocuments() : Promise.resolve(null),
    ]);
    setData(docs);
    if (rem) setRemoved(rem.documents);
    api.stats().then(setStats).catch(() => {});
  }

  async function restore(id, filename) {
    try {
      await api.restoreDocument(id);
      setNotice({ text: `Restored ${filename}.` });
      await reload();
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => {
    setLoading(true);
    api
      .documents(dept || null, dtype || null)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [dept, dtype]);

  // The open record follows the URL (#documents/<id>), so links from other
  // screens open it and the back button closes it.
  useEffect(() => {
    const sync = () => {
      const id = decodeURIComponent(
        (window.location.hash.match(/^#documents\/(.+)$/) || [])[1] || "",
      );
      if (!id) return setSelected(null);
      api
        .document(id)
        .then(setSelected)
        .catch((e) => setError(e.message));
    };
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  function open(docId) {
    window.location.hash = `documents/${encodeURIComponent(docId)}`;
  }

  const needle = filter.trim().toLowerCase();
  const source =
    view === "review" ? reviewQueue || [] : view === "removed" ? removed || [] : data?.documents || [];
  const docsToShow = source.filter(
    (d) =>
      !needle ||
      [d.filename, d.summary, d.subject, d.department, d.doc_type]
        .filter(Boolean)
        .some((v) => v.toLowerCase().includes(needle)),
  );

  if (selected) {
    return (
      <DocumentDetail
        key={selected.doc_id}
        doc={selected}
        canEdit={canEdit}
        onRemoved={async (d) => {
          setNotice({ text: `Removed ${d.filename} from the archive.`, undoId: d.doc_id, filename: d.filename });
          window.location.hash = "documents";
          await reload();
        }}
        onBack={() => {
          // back to wherever the document was opened from (Search, Ask,
          // Insights…); a document opened from a pasted link has nowhere to
          // go back to, so it falls back to the list
          if (window.history.length > 1 && cameFromApp) window.history.back();
          else window.location.hash = "documents";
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
            <DownloadButton path="/documents/export.csv" filename="kmrl_inventory.csv">
              Export inventory (CSV)
            </DownloadButton>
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
            ["all", "All documents"],
            ["review", `Needs review${reviewQueue != null ? ` (${reviewQueue.length})` : ""}`],
            ...(canEdit && removed?.length ? [["removed", `Removed (${removed.length})`]] : []),
          ].map(([mode, text]) => (
            <button
              key={mode}
              role="tab"
              aria-selected={view === mode}
              onClick={() => setView(mode)}
              className={`rounded-md px-3 py-1.5 text-sm transition-colors ${
                view === mode
                  ? "bg-raised text-ink"
                  : "text-ink/50 hover:text-ink"
              }`}
            >
              {text}
            </button>
          ))}
        </div>
        <div className="flex flex-1 flex-wrap gap-2 sm:justify-end">
          <input
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            aria-label="Filter by name or summary"
            placeholder="Filter by name or summary"
            className="field min-w-0 flex-1 py-2 sm:max-w-xs"
          />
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
          {(dept || dtype || filter) && (
            <button
              onClick={() => {
                setDept("");
                setDtype("");
                setFilter("");
              }}
              className="btn btn-quiet btn-sm"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {notice && (
        <div role="status" className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-raised/60 px-4 py-3 text-sm text-ink/80">
          <span>{notice.text}</span>
          <span className="flex gap-3">
            {notice.undoId && (
              <button
                type="button"
                className="font-medium text-brand hover:underline"
                onClick={() => restore(notice.undoId, notice.filename)}
              >
                Undo
              </button>
            )}
            <button type="button" className="text-ink/45 hover:text-ink" onClick={() => setNotice(null)}>
              Dismiss
            </button>
          </span>
        </div>
      )}
      {error && <ErrorBox message={error} />}
      {loading && <Spinner label="Loading documents…" />}

      {data && !loading && (
        <div className="panel overflow-hidden">
          {docsToShow.length === 0 && (
            <div className="px-6 py-12 text-center text-sm text-ink/50">
              {needle || dept || dtype
                ? "No documents match these filters."
                : view === "removed"
                  ? "Nothing has been removed."
                  : reviewMode
                  ? "Nothing needs review. Every label is either confident or already checked by a person."
                  : "No documents yet. Upload some, or organize a folder to bring its files in."}
            </div>
          )}
          <ul className="divide-y divide-line">
            {docsToShow.map((doc) =>
              view === "removed" ? (
                <li key={doc.doc_id} className="flex items-center justify-between gap-4 px-5 py-4 sm:px-6">
                  <div className="min-w-0">
                    <div className="truncate text-[15px] text-ink/70">{doc.filename}</div>
                    <div className="mt-1 text-xs text-ink/40">
                      Not shown in search, answers or listings
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-quiet btn-sm shrink-0"
                    onClick={() => restore(doc.doc_id, doc.filename)}
                  >
                    Restore
                  </button>
                </li>
              ) : (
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
              ),
            )}
          </ul>
        </div>
      )}
    </div>
  );
}
