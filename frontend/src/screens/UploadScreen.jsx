import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, PageHeader, SectionCard } from "./ui";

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

  const ready = items.filter((i) => i.status === "ready").length;

  return (
    <div>
      <PageHeader title="Upload">
        Files are accepted straight away. Converting, classifying, summarizing
        and indexing run in the background on this machine, so you can keep
        working while they finish.
      </PageHeader>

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
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        role="button"
        tabIndex={0}
        className={`flex cursor-pointer flex-col items-center rounded-2xl border border-dashed px-6 py-16 text-center transition-colors ${
          dragOver
            ? "border-brand bg-brand/5"
            : "border-line-strong bg-surface hover:border-brand/40"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          hidden
          onChange={(e) => handleFiles(e.target.files)}
        />
        <svg aria-hidden="true" viewBox="0 0 24 24" className="h-8 w-8 text-brand">
          <path d="M12 16V4m0 0l-4.5 4.5M12 4l4.5 4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M4 15v3a2 2 0 002 2h12a2 2 0 002-2v-3" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
        <div className="display mt-5 text-[26px] text-ink">
          Drop files here, or choose them
        </div>
        <div className="mt-2 max-w-md text-sm leading-6 text-ink/50">
          PDF, Word, Excel, scanned images, email, and DXF or DWG drawings.
          Several at once is fine.
        </div>
      </div>

      {error && (
        <div className="mt-5">
          <ErrorBox message={error} />
        </div>
      )}

      {items.length > 0 && (
        <SectionCard
          flush
          className="mt-8"
          title="This session"
          actions={
            <span className="text-[13px] text-ink/50">
              {ready} of {items.length} done
              {processing > 0 && (
                <span className="ml-2 inline-flex items-center gap-1.5 text-accent">
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" />
                  {processing} processing
                </span>
              )}
            </span>
          }
        >
          <ul className="divide-y divide-line">
            {items.map((i) => (
              <li
                key={i.key}
                className="flex flex-col gap-2 px-5 py-3.5 text-sm sm:flex-row sm:items-center sm:justify-between sm:px-6"
              >
                <span className="truncate text-ink/85">{i.filename}</span>
                <span className="flex shrink-0 flex-wrap items-center gap-1.5">
                  {i.status === "processing" && (
                    <span className="text-[13px] text-ink/45">
                      Converting, classifying, indexing…
                    </span>
                  )}
                  {i.status === "error" && (
                    <span className="text-[13px] text-danger">
                      Failed: {i.error || "unknown error"}
                    </span>
                  )}
                  {i.status === "ready" && i.record?.kind === "cad" && (
                    <Badge tone="amber">CAD drawing, catalogued</Badge>
                  )}
                  {i.status === "ready" && i.record?.kind === "document" && (
                    <>
                      <Badge>{i.record.classification.department}</Badge>
                      <Badge tone="plain">
                        {i.record.classification.doc_type}
                      </Badge>
                    </>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </SectionCard>
      )}

      {record && record.kind === "document" && (
        <SectionCard className="mt-6" title="Latest finished">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="font-medium text-ink">{record.filename}</span>
            <Badge>{record.classification.department}</Badge>
            <Badge tone="plain">{record.classification.doc_type}</Badge>
            <span className="text-[13px] text-ink/45">
              {record.classification.date && `${record.classification.date}, `}
              {(record.classification.confidence * 100).toFixed(0)}% confident,{" "}
              {record.chunks_indexed} passages
            </span>
          </div>
          {record.summary.summary && (
            <p className="mt-4 max-w-3xl text-[15px] leading-7 text-ink/75">
              {record.summary.summary}
            </p>
          )}
          {record.summary.key_points?.length > 0 && (
            <ul className="mt-4 max-w-3xl space-y-2">
              {record.summary.key_points.map((kp, i) => (
                <li key={i} className="flex gap-3 text-sm leading-6 text-ink/65">
                  <span aria-hidden="true" className="mt-[9px] h-1.5 w-1.5 shrink-0 rounded-full bg-brand/70" />
                  {kp}
                </li>
              ))}
            </ul>
          )}
        </SectionCard>
      )}

      {record && record.kind === "cad" && (
        <SectionCard className="mt-6" title="Latest finished drawing">
          <div className="font-medium text-ink">{record.filename}</div>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-ink/60">
            Engineering drawings are catalogued, not converted. Their metadata
            and annotations are indexed for search and the original file is
            left untouched.
          </p>
          <div className="mt-3 flex flex-wrap gap-1.5">
            <Badge tone="amber">{record.format?.toUpperCase()}</Badge>
            <Badge tone="plain">{record.layers?.length ?? 0} layers</Badge>
            <Badge tone="plain">
              {record.text_entities?.length ?? 0} text annotations
            </Badge>
          </div>
        </SectionCard>
      )}
    </div>
  );
}
