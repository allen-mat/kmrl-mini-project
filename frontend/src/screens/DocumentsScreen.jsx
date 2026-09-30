import { useEffect, useMemo, useState } from "react";
import {
  Copy,
  DownloadSimple,
  File,
  FileDoc,
  FilePdf,
  FileXls,
  Files,
  FunnelSimple,
  Image,
  Ruler,
} from "@phosphor-icons/react";
import { api, BASE } from "../api";
import DocumentDetail from "./DocumentDetail";
import { Badge, EmptyState, ErrorBox, PageHeader, SkeletonRows, pct } from "./ui";

export function FileIcon({ name, kind, size = 20 }) {
  const ext = (name || "").split(".").pop().toLowerCase();
  const Icon =
    kind === "cad" || ["dxf", "dwg"].includes(ext) ? Ruler
    : ext === "pdf" ? FilePdf
    : ["doc", "docx"].includes(ext) ? FileDoc
    : ["xls", "xlsx", "csv"].includes(ext) ? FileXls
    : ["png", "jpg", "jpeg", "tif", "tiff"].includes(ext) ? Image
    : File;
  return <Icon size={size} className="shrink-0 text-ink/50" />;
}

export default function DocumentsScreen() {
  const [data, setData] = useState(null);
  const [stats, setStats] = useState(null);
  const [dept, setDept] = useState("");
  const [dtype, setDtype] = useState("");
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState(null); // full record
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [dupes, setDupes] = useState(null);
  const [showDupes, setShowDupes] = useState(false);
  const [reviewMode, setReviewMode] = useState(false);
  const [reviewQueue, setReviewQueue] = useState(null);

  const refreshQueue = () =>
    api.reviewQueue().then((r) => setReviewQueue(r.queue)).catch(() => {});

  useEffect(() => {
    api.stats().then(setStats).catch(() => {});
    api
      .duplicates()
      .then((r) => setDupes(r.pairs))
      .catch(() => {});
    refreshQueue();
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

  const docs = useMemo(() => {
    const base = reviewMode ? reviewQueue || [] : data?.documents || [];
    const q = filter.trim().toLowerCase();
    return q ? base.filter((d) => d.filename.toLowerCase().includes(q)) : base;
  }, [reviewMode, reviewQueue, data, filter]);

  const total = data?.documents?.length ?? 0;
  const filtersOn = dept || dtype || filter;

  return (
    <div>
      <PageHeader
        title="Documents"
        actions={
          stats?.total > 0 && (
            <a href={`${BASE}/documents/export.csv`} download className="btn">
              <DownloadSimple />
              Export CSV
            </a>
          )
        }
      >
        Everything that has been processed, with its department, type and
        summary. Open a document to see what was found in it.
      </PageHeader>

      {dupes?.length > 0 && (
        <div className="mb-4 rounded-xl bg-accent/10 text-accent">
          <div className="flex items-center gap-2.5 px-4 py-2.5 text-[13.5px]">
            <Copy size={18} className="shrink-0" />
            <span className="flex-1">
              {dupes.length} pair{dupes.length > 1 ? "s" : ""} of documents look
              like near-duplicates, such as re-scans or revisions.
            </span>
            <button onClick={() => setShowDupes((v) => !v)} className="font-medium hover:underline">
              {showDupes ? "Hide" : "Review"}
            </button>
          </div>
          {showDupes && (
            <ul className="space-y-1.5 border-t border-accent/15 px-4 py-3 text-[13px] text-ink">
              {dupes.map((p, i) => (
                <li key={i} className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                  <span className="font-medium">{p.documents[0].filename}</span>
                  <span className="text-ink/50">and</span>
                  <span className="font-medium">{p.documents[1].filename}</span>
                  <span className="text-ink/55">{pct(p.score)} similar</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div role="tablist" aria-label="View" className="inline-flex gap-0.5 rounded-lg bg-raised p-[3px]">
          {[
            [false, "All", total],
            [true, "Needs review", reviewQueue?.length],
          ].map(([mode, text, n]) => (
            <button
              key={String(mode)}
              role="tab"
              aria-selected={reviewMode === mode}
              onClick={() => setReviewMode(mode)}
              className={`rounded-md px-3 py-1.5 text-[13px] font-medium transition-colors ${
                reviewMode === mode
                  ? "bg-surface text-ink shadow-[0_1px_2px_rgba(20,36,32,0.08)]"
                  : "text-ink/60 hover:text-ink"
              }`}
            >
              {text}
              {n != null && <span className="ml-1.5 tabular-nums text-ink/50">{n}</span>}
            </button>
          ))}
        </div>
        <select
          value={dept}
          onChange={(e) => setDept(e.target.value)}
          aria-label="Department"
          className="field w-auto min-w-44"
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
          className="field w-auto min-w-36"
        >
          <option value="">All types</option>
          {data?.doc_types?.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <label className="relative min-w-52 flex-1">
          <FunnelSimple size={16} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-ink/45" />
          <input
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="Filter by file name"
            aria-label="Filter by file name"
            className="field pl-9"
          />
        </label>
        {filtersOn && (
          <button
            onClick={() => {
              setDept("");
              setDtype("");
              setFilter("");
            }}
            className="btn"
          >
            Clear
          </button>
        )}
      </div>

      {error && <ErrorBox message={error} />}
      {loading && <SkeletonRows rows={6} />}

      {data && !loading && (
        <div className="panel overflow-hidden">
          {docs.length === 0 ? (
            reviewMode ? (
              <EmptyState icon={Files} title="Nothing needs review">
                Every label is either confident or already checked by a person.
              </EmptyState>
            ) : filtersOn ? (
              <EmptyState icon={FunnelSimple} title="No documents match these filters">
                Try another department or type, or clear the filters.
              </EmptyState>
            ) : (
              <EmptyState icon={Files} title="No documents yet">
                Upload files, or organize a folder to bring its files in.
              </EmptyState>
            )
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px] table-fixed border-collapse text-left">
                <colgroup>
                  <col />
                  <col className="w-[9.5rem]" />
                  <col className="w-[9rem]" />
                  <col className="w-[7.5rem]" />
                  <col className="w-[7rem]" />
                </colgroup>
                <thead>
                  <tr className="border-b border-line text-[12.5px] text-ink/60">
                    <th className="px-4 py-2.5 font-medium">Name</th>
                    <th className="px-4 py-2.5 font-medium">Department</th>
                    <th className="px-4 py-2.5 font-medium">Type</th>
                    <th className="px-4 py-2.5 font-medium">Date</th>
                    <th className="px-4 py-2.5 text-right font-medium">Confidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {docs.map((doc) => (
                    <tr
                      key={doc.doc_id}
                      onClick={() => open(doc.doc_id)}
                      className="cursor-pointer transition-colors hover:bg-raised/60"
                    >
                      <td className="px-4 py-3">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            open(doc.doc_id);
                          }}
                          className="flex w-full min-w-0 items-center gap-2.5 text-left"
                        >
                          <FileIcon name={doc.filename} kind={doc.kind} />
                          <span className="min-w-0">
                            <span className="block truncate font-medium">{doc.filename}</span>
                            {(doc.summary || doc.subject) && (
                              <span className="block truncate text-[13px] text-ink/55">
                                {doc.summary || doc.subject}
                              </span>
                            )}
                          </span>
                        </button>
                      </td>
                      {doc.kind === "cad" ? (
                        <td colSpan={2} className="px-4 py-3">
                          <Badge tone="plain">CAD drawing</Badge>
                        </td>
                      ) : (
                        <>
                          <td className="truncate px-4 py-3">{doc.department}</td>
                          <td className="truncate px-4 py-3">
                            {doc.doc_type}
                            {doc.language && doc.language !== "en" && (
                              <span className="ml-1.5 text-xs text-ink/50">{doc.language}</span>
                            )}
                          </td>
                        </>
                      )}
                      <td className="px-4 py-3 text-[13px] whitespace-nowrap text-ink/60 tabular-nums">
                        {doc.date || "-"}
                      </td>
                      <td className="px-4 py-3 text-right text-[13px] tabular-nums">
                        {doc.kind === "cad" || doc.confidence == null ? (
                          <span className="text-ink/40">-</span>
                        ) : (
                          <span className={doc.confidence < 0.7 ? "font-medium text-accent" : undefined}>
                            {pct(doc.confidence)}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {selected && (
        <DocumentDetail
          key={selected.doc_id}
          doc={selected}
          onClose={() => {
            setSelected(null);
            refreshQueue();
          }}
          onChanged={(updated) =>
            setData((d) =>
              d && {
                ...d,
                documents: d.documents.map((x) =>
                  x.doc_id === updated.doc_id ? { ...x, ...updated } : x,
                ),
              },
            )
          }
        />
      )}
    </div>
  );
}
