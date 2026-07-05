import { useRef, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Spinner } from "./ui";

export default function UploadScreen() {
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(null); // {done, total, current}
  const [record, setRecord] = useState(null);
  const [batch, setBatch] = useState([]); // completed records this session
  const [error, setError] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef(null);

  async function handleFiles(fileList) {
    const files = Array.from(fileList || []).filter(Boolean);
    if (!files.length) return;
    setBusy(true);
    setError(null);
    setRecord(null);
    for (let i = 0; i < files.length; i++) {
      setProgress({ done: i, total: files.length, current: files[i].name });
      try {
        const rec = await api.upload(files[i]);
        setRecord(rec);
        setBatch((b) => [rec, ...b]);
      } catch (err) {
        setError(`${files[i].name}: ${err.message}`);
      }
    }
    setProgress(null);
    setBusy(false);
  }

  return (
    <div>
      <h2 className="mb-1 text-2xl font-bold">Upload a document</h2>
      <p className="mb-5 text-sm text-ink/60">
        Runs the full pipeline locally: convert → classify → summarize → index.
        CAD files are catalogued, never converted.
      </p>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={`mb-6 cursor-pointer rounded-2xl border-2 border-dashed p-12 text-center transition-colors ${
          dragOver
            ? "border-brand bg-brand/5"
            : "border-ink/15 bg-surface hover:border-brand/50"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          hidden
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="mb-1 text-3xl">📄</div>
        <div className="font-semibold">
          Drop files here, or click to choose
        </div>
        <div className="mt-1 text-xs text-ink/50">
          PDF · DOCX · XLSX · scans/images · email · DXF/DWG — multiple files
          supported
        </div>
      </div>

      {busy && (
        <Spinner
          label={
            progress
              ? `processing ${progress.current} (${progress.done + 1}/${progress.total}) — converting, classifying, summarizing, indexing…`
              : "processing on-device…"
          }
        />
      )}
      {error && <ErrorBox message={error} />}

      {record && record.kind === "document" && (
        <div className="rounded-xl border border-ink/10 bg-surface p-6 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <div className="font-semibold">{record.filename}</div>
            <Badge tone="plain">{record.chunks_indexed} chunks indexed</Badge>
          </div>
          <div className="mb-4 flex flex-wrap gap-1.5">
            <Badge>{record.classification.department}</Badge>
            <Badge tone="amber">{record.classification.doc_type}</Badge>
            {record.classification.date && (
              <Badge tone="plain">{record.classification.date}</Badge>
            )}
            <Badge tone="plain">
              confidence {(record.classification.confidence * 100).toFixed(0)}%
            </Badge>
          </div>
          <h3 className="mb-1 text-sm font-bold uppercase tracking-wide text-brand">
            Summary
          </h3>
          <p className="mb-3 text-sm text-ink/80">{record.summary.summary}</p>
          {record.summary.key_points?.length > 0 && (
            <>
              <h3 className="mb-1 text-sm font-bold uppercase tracking-wide text-brand">
                Key points
              </h3>
              <ul className="list-disc space-y-1 pl-5 text-sm text-ink/80">
                {record.summary.key_points.map((kp, i) => (
                  <li key={i}>{kp}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}

      {record && record.kind === "cad" && (
        <div className="rounded-xl border border-accent/40 bg-accent/5 p-6">
          <div className="mb-2 font-semibold">{record.filename}</div>
          <p className="mb-3 text-sm text-ink/70">
            Engineering drawing detected — <strong>catalogued, not
            converted</strong>. Metadata and annotations are indexed for
            search; the original file is untouched.
          </p>
          <div className="flex flex-wrap gap-1.5">
            <Badge tone="amber">{record.format?.toUpperCase()}</Badge>
            <Badge tone="plain">{record.layers?.length ?? 0} layers</Badge>
            <Badge tone="plain">
              {record.text_entities?.length ?? 0} text annotations
            </Badge>
          </div>
        </div>
      )}

      {batch.length > 1 && (
        <div className="mt-6">
          <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-brand">
            Processed this session
          </h3>
          <div className="overflow-hidden rounded-xl border border-ink/10 bg-surface">
            {batch.map((r, i) => (
              <div
                key={`${r.doc_id}-${i}`}
                className="flex items-center justify-between border-b border-ink/5 px-4 py-2.5 text-sm last:border-0"
              >
                <span className="truncate font-medium">{r.filename}</span>
                <span className="flex shrink-0 gap-1.5">
                  {r.kind === "cad" ? (
                    <Badge tone="amber">CAD · catalogued</Badge>
                  ) : (
                    <>
                      <Badge>{r.classification.department}</Badge>
                      <Badge tone="amber">{r.classification.doc_type}</Badge>
                    </>
                  )}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
