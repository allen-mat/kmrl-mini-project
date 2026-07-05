import { useEffect, useState } from "react";
import { api, BASE } from "../api";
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

function LabelEditor({ doc, onSaved }) {
  const [taxonomy, setTaxonomy] = useState(null);
  const [dept, setDept] = useState(doc.department || "");
  const [dtype, setDtype] = useState(doc.doc_type || "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.documents(null, null).then(setTaxonomy).catch(() => {});
  }, []);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const updated = await api.updateLabels(doc.doc_id, {
        department: dept,
        docType: dtype,
      });
      onSaved(updated);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mb-4 rounded-lg border border-accent/40 bg-accent/5 p-3">
      <div className="mb-2 text-xs font-bold uppercase tracking-wide text-ink/60">
        Fix classification — saved corrections become training data
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={dept}
          onChange={(e) => setDept(e.target.value)}
          className="rounded-lg border border-ink/15 bg-surface px-2 py-1.5 text-xs"
        >
          {taxonomy?.departments?.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <select
          value={dtype}
          onChange={(e) => setDtype(e.target.value)}
          className="rounded-lg border border-ink/15 bg-surface px-2 py-1.5 text-xs"
        >
          {taxonomy?.doc_types?.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <button
          onClick={save}
          disabled={saving}
          className="rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-dark disabled:opacity-40"
        >
          {saving ? "Saving…" : "Save labels"}
        </button>
      </div>
      {error && <div className="mt-2 text-xs text-red-600">{error}</div>}
    </div>
  );
}

function DocumentDetail({ doc: initialDoc, onBack }) {
  const [doc, setDoc] = useState(initialDoc);
  const [similar, setSimilar] = useState(null);
  const [editing, setEditing] = useState(false);

  useEffect(() => {
    api
      .similar(doc.doc_id)
      .then((r) => setSimilar(r.similar))
      .catch(() => setSimilar([]));
  }, [doc.doc_id]);

  return (
    <div>
      <button
        onClick={onBack}
        className="mb-4 text-sm font-semibold text-brand hover:underline"
      >
        ← All documents
      </button>
      <div className="rounded-xl border border-ink/10 bg-surface p-6 shadow-sm">
        <h2 className="mb-2 text-xl font-bold">{doc.filename}</h2>
        <div className="mb-4 flex flex-wrap items-center gap-1.5">
          {doc.kind === "cad" ? (
            <Badge tone="amber">CAD · catalogued, never converted</Badge>
          ) : (
            <>
              <Badge>{doc.department}</Badge>
              <Badge tone="amber">{doc.doc_type}</Badge>
              {doc.date && <Badge tone="plain">{doc.date}</Badge>}
              {doc.confidence != null && (
                <Badge tone="plain">
                  confidence {(doc.confidence * 100).toFixed(0)}%
                </Badge>
              )}
              {doc.corrected && <Badge tone="amber">✓ human-corrected</Badge>}
              <button
                onClick={() => setEditing((v) => !v)}
                className="rounded-full border border-ink/15 px-2.5 py-0.5 text-[11px] font-semibold text-ink/60 hover:border-brand hover:text-brand"
              >
                {editing ? "cancel" : "✎ fix labels"}
              </button>
            </>
          )}
          <Badge tone="plain">{doc.chunks} chunks indexed</Badge>
        </div>

        {editing && (
          <LabelEditor
            doc={doc}
            onSaved={(updated) => {
              setDoc(updated);
              setEditing(false);
            }}
          />
        )}

        {doc.summary && (
          <>
            <h3 className="mb-1 text-sm font-bold uppercase tracking-wide text-brand">
              Summary
            </h3>
            <p className="mb-3 text-sm text-ink/80">{doc.summary}</p>
          </>
        )}
        {doc.key_points?.length > 0 && (
          <>
            <h3 className="mb-1 text-sm font-bold uppercase tracking-wide text-brand">
              Key points
            </h3>
            <ul className="mb-4 list-disc space-y-1 pl-5 text-sm text-ink/80">
              {doc.key_points.map((kp, i) => (
                <li key={i}>{kp}</li>
              ))}
            </ul>
          </>
        )}

        {doc.entities &&
          Object.values(doc.entities).some((v) => v?.length > 0) && (
            <>
              <h3 className="mb-1 text-sm font-bold uppercase tracking-wide text-brand">
                Extracted details
              </h3>
              <div className="mb-4 grid gap-3 rounded-lg border border-ink/10 bg-paper p-4 text-sm sm:grid-cols-2">
                {doc.entities.deadlines?.length > 0 && (
                  <div className="sm:col-span-2">
                    <div className="mb-1 text-xs font-bold text-amber-700 dark:text-amber-300">
                      ⏰ Deadlines / actions
                    </div>
                    {doc.entities.deadlines.map((d, i) => (
                      <div key={i} className="text-ink/80">
                        {d.date && (
                          <span className="font-semibold">{d.date} — </span>
                        )}
                        {d.what}
                      </div>
                    ))}
                  </div>
                )}
                {[
                  ["reference_numbers", "Reference numbers"],
                  ["amounts", "Amounts"],
                  ["addressed_to", "Addressed to"],
                  ["dates", "Dates mentioned"],
                ].map(
                  ([key, label]) =>
                    doc.entities[key]?.length > 0 && (
                      <div key={key}>
                        <div className="mb-1 text-xs font-bold text-ink/50">
                          {label}
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {doc.entities[key].map((v, i) => (
                            <Badge key={i} tone="plain">
                              {v}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    ),
                )}
              </div>
            </>
          )}

        {doc.cad_meta && (
          <>
            <h3 className="mb-1 text-sm font-bold uppercase tracking-wide text-brand">
              Drawing metadata
            </h3>
            <pre className="mb-4 overflow-x-auto rounded-lg bg-paper p-3 text-xs text-ink/70">
              {JSON.stringify(doc.cad_meta, null, 2)}
            </pre>
          </>
        )}

        {doc.markdown && (
          <a
            href={`${BASE}/documents/${doc.doc_id}/markdown`}
            download
            className="mb-3 inline-block rounded-lg border border-brand px-4 py-2 text-sm font-semibold text-brand hover:bg-brand/5"
          >
            ↓ Download Markdown
          </a>
        )}
        {doc.markdown && (
          <details>
            <summary className="cursor-pointer text-sm font-semibold text-brand">
              Converted content (Markdown)
            </summary>
            <pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap rounded-lg bg-paper p-4 text-xs leading-relaxed text-ink/80">
              {doc.markdown}
            </pre>
          </details>
        )}

        {similar?.length > 0 && (
          <div className="mt-5 border-t border-ink/10 pt-4">
            <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-brand">
              Related documents
            </h3>
            <div className="flex flex-wrap gap-2">
              {similar.map((s) => (
                <span
                  key={s.doc_id}
                  className="inline-flex items-center gap-2 rounded-lg border border-ink/10 bg-paper px-3 py-1.5 text-xs"
                >
                  <span className="font-semibold">{s.filename}</span>
                  <Badge tone="plain">
                    {(s.score * 100).toFixed(0)}%
                  </Badge>
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
