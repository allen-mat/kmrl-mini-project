import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import {
  Badge,
  ErrorBox,
  PageHeader,
  SectionCard,
  Spinner,
  StatCard,
} from "./ui";

const POLL_MS = 2000;

// The upload endpoint now returns immediately; the full record arrives later
// via GET /documents/{id}. Map that flat store row back to the shape the
// result cards render.
function toRecord(doc) {
  if (doc.kind === "cad") {
    return {
      doc_id: doc.doc_id,
      filename: doc.filename,
      kind: "cad",
      ...(doc.cad_meta || {}),
    };
  }
  return {
    doc_id: doc.doc_id,
    filename: doc.filename,
    kind: "document",
    chunks_indexed: doc.chunks,
    classification: {
      department: doc.department,
      doc_type: doc.doc_type,
      date: doc.date,
      confidence: doc.confidence ?? 0,
    },
    summary: { summary: doc.summary, key_points: doc.key_points || [] },
  };
}

export default function UploadScreen() {
  // {key, doc_id, filename, status: 'processing'|'ready'|'error', record?, error?}
  const [items, setItems] = useState([]);
  const [error, setError] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef(null);

  async function handleFiles(fileList) {
    const files = Array.from(fileList || []).filter(Boolean);
    if (!files.length) return;
    setError(null);
    for (const f of files) {
      try {
        const res = await api.upload(f); // fast: processing runs server-side
        setItems((xs) => [
          {
            key: `${res.doc_id}-${Date.now()}`,
            doc_id: res.doc_id,
            filename: res.filename,
            status: "processing",
          },
          ...xs,
        ]);
      } catch (err) {
        setError(`${f.name}: ${err.message}`);
      }
    }
  }

  // Poll in-flight uploads until the pipeline marks them ready or failed.
  useEffect(() => {
    if (!items.some((i) => i.status === "processing")) return;
    const t = setInterval(async () => {
      const next = await Promise.all(
        items.map(async (i) => {
          if (i.status !== "processing") return i;
          try {
            const doc = await api.document(i.doc_id);
            if (doc.status === "ready")
              return { ...i, status: "ready", record: toRecord(doc) };
            if (doc.status === "error")
              return { ...i, status: "error", error: doc.error };
          } catch {
            /* transient — keep polling */
          }
          return i;
        })
      );
      setItems(next);
    }, POLL_MS);
    return () => clearInterval(t);
  }, [items]);

  const processing = items.filter((i) => i.status === "processing").length;
  const record = items.find((i) => i.status === "ready")?.record ?? null;

  return (
    <div>
      <PageHeader title="Upload documents" eyebrow="Ingestion">
        Files are accepted instantly; the pipeline (convert → classify →
        summarize → index) runs in the background on this machine. You can
        keep working — results appear below as they finish.
      </PageHeader>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(18rem,0.85fr)]">
        <SectionCard
          title="Drop files into the queue"
          eyebrow="Upload bay"
          description="Officers can add multiple files at once. Processing continues in the background while you browse the archive."
        >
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
            className={`cursor-pointer rounded-[1.75rem] border-2 border-dashed px-6 py-12 text-center transition-colors ${
              dragOver
                ? "border-brand bg-brand/6"
                : "border-ink/12 bg-paper/72 hover:border-brand/35"
            }`}
          >
            <input
              ref={inputRef}
              type="file"
              multiple
              hidden
              onChange={(e) => handleFiles(e.target.files)}
            />
            <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full border border-brand/18 bg-brand/8 font-display text-xl font-bold text-brand">
              IN
            </div>
            <div className="font-display text-xl font-bold">
              Drop files here, or click to choose
            </div>
            <div className="mx-auto mt-2 max-w-xl text-sm leading-6 text-ink/56">
              PDF, DOCX, XLSX, scans/images, email, DXF, and DWG are supported.
              Files are queued immediately, then processed one by one.
            </div>
          </div>
        </SectionCard>

        <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-1">
          <StatCard
            value={items.length}
            label="uploads this session"
            tone="plain"
          />
          <StatCard
            value={processing}
            label="currently processing"
            tone="amber"
          />
          <StatCard
            value={items.filter((i) => i.status === "ready").length}
            label="completed"
            tone="teal"
          />
        </div>
      </div>

      {processing > 0 && (
        <Spinner
          label={`processing ${processing} document${
            processing > 1 ? "s" : ""
          } in the background — converting, classifying, summarizing, indexing…`}
        />
      )}
      {error && <ErrorBox message={error} />}

      {record && record.kind === "document" && (
        <SectionCard
          title="Latest processed document"
          eyebrow="Ready"
          className="mt-5"
        >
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
        </SectionCard>
      )}

      {record && record.kind === "cad" && (
        <SectionCard
          title="Latest processed drawing"
          eyebrow="CAD handling"
          className="mt-5 border-accent/30 bg-accent/6"
        >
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
        </SectionCard>
      )}

      {items.length > 0 && (
        <SectionCard
          title="Uploads this session"
          eyebrow="Queue activity"
          className="mt-6 overflow-hidden p-0"
        >
            {items.map((i) => (
              <div
                key={i.key}
                className="flex flex-col gap-2 border-t border-ink/6 px-4 py-3 text-sm first:border-t-0 sm:flex-row sm:items-center sm:justify-between"
              >
                <span className="truncate font-medium">{i.filename}</span>
                <span className="flex shrink-0 flex-wrap gap-1.5">
                  {i.status === "processing" && (
                    <Badge tone="plain">processing…</Badge>
                  )}
                  {i.status === "error" && (
                    <Badge tone="amber">failed · {i.error || "error"}</Badge>
                  )}
                  {i.status === "ready" && i.record?.kind === "cad" && (
                    <Badge tone="amber">CAD · catalogued</Badge>
                  )}
                  {i.status === "ready" && i.record?.kind === "document" && (
                    <>
                      <Badge>{i.record.classification.department}</Badge>
                      <Badge tone="amber">
                        {i.record.classification.doc_type}
                      </Badge>
                    </>
                  )}
                </span>
              </div>
            ))}
        </SectionCard>
      )}
    </div>
  );
}
