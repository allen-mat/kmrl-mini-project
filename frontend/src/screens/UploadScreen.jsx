import { useRef, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Spinner } from "./ui";

export default function UploadScreen() {
  const [busy, setBusy] = useState(false);
  const [record, setRecord] = useState(null);
  const [error, setError] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef(null);

  async function handleFile(file) {
    if (!file) return;
    setBusy(true);
    setError(null);
    setRecord(null);
    try {
      setRecord(await api.upload(file));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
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
          handleFile(e.dataTransfer.files?.[0]);
        }}
        onClick={() => inputRef.current?.click()}
        className={`mb-6 cursor-pointer rounded-2xl border-2 border-dashed p-12 text-center transition-colors ${
          dragOver
            ? "border-brand bg-brand/5"
            : "border-ink/15 bg-white hover:border-brand/50"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          hidden
          onChange={(e) => handleFile(e.target.files?.[0])}
        />
        <div className="mb-1 text-3xl">📄</div>
        <div className="font-semibold">
          Drop a file here, or click to choose
        </div>
        <div className="mt-1 text-xs text-ink/50">
          PDF · DOCX · XLSX · scans/images · email · DXF/DWG
        </div>
      </div>

      {busy && (
        <Spinner label="processing on-device — converting, classifying, summarizing, indexing…" />
      )}
      {error && <ErrorBox message={error} />}

      {record && record.kind === "document" && (
        <div className="rounded-xl border border-ink/10 bg-white p-6 shadow-sm">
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
    </div>
  );
}
