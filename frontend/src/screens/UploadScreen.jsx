import { useEffect, useRef, useState } from "react";
import { UploadSimple } from "@phosphor-icons/react";
import { api } from "../api";
import DocumentDetail from "./DocumentDetail";
import { FileIcon } from "./DocumentsScreen";
import { Badge, ErrorBox, PageHeader, SectionCard } from "./ui";

const POLL_MS = 2000;

export default function UploadScreen() {
  // {key, doc_id, filename, status: 'processing'|'ready'|'error', doc?, error?}
  const [items, setItems] = useState([]);
  const [error, setError] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const [selected, setSelected] = useState(null);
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
    if (inputRef.current) inputRef.current.value = ""; // same file can be picked again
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
            if (doc.status === "ready") return { ...i, status: "ready", doc };
            if (doc.status === "error")
              return { ...i, status: "error", error: doc.error };
          } catch {
            /* transient; keep polling */
          }
          return i;
        }),
      );
      setItems(next);
    }, POLL_MS);
    return () => clearInterval(t);
  }, [items]);

  const processing = items.filter((i) => i.status === "processing").length;
  const ready = items.filter((i) => i.status === "ready").length;

  return (
    <div>
      <PageHeader title="Upload">
        Files are read, sorted and summarised in the background on this machine.
        You can keep working while they finish.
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
        className={`flex flex-col items-center rounded-xl border-[1.5px] border-dashed px-6 py-12 text-center transition-colors ${
          dragOver ? "border-brand bg-brand/5" : "border-line-strong bg-surface"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          hidden
          onChange={(e) => handleFiles(e.target.files)}
        />
        <UploadSimple size={34} className="text-brand" />
        <div className="mt-3 text-base font-semibold">Drop files here</div>
        <div className="mt-1 text-ink/60">
          PDF, Word, Excel, scanned images, email, and DXF or DWG drawings
        </div>
        <button onClick={() => inputRef.current?.click()} className="btn mt-4">
          Choose files
        </button>
      </div>

      {error && (
        <div className="mt-5">
          <ErrorBox message={error} />
        </div>
      )}

      {items.length > 0 && (
        <SectionCard
          flush
          className="mt-6"
          title="This session"
          actions={
            <span className="text-[13px] text-ink/60">
              {ready} of {items.length} done
              {processing > 0 && `, ${processing} still processing`}
            </span>
          }
        >
          <ul className="divide-y divide-line">
            {items.map((i) => (
              <li
                key={i.key}
                className="flex flex-col gap-2 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <span className="flex min-w-0 items-center gap-2.5 font-medium">
                  <FileIcon name={i.filename} kind={i.doc?.kind} />
                  <span className="truncate">{i.filename}</span>
                </span>
                <span className="flex shrink-0 flex-wrap items-center gap-1.5 text-[13px]">
                  {i.status === "processing" && (
                    <span className="flex items-center gap-2 text-ink/60">
                      <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-brand/25 border-t-brand" />
                      Reading, sorting and summarising
                    </span>
                  )}
                  {i.status === "error" && (
                    <Badge tone="bad">Failed: {i.error || "unknown error"}</Badge>
                  )}
                  {i.status === "ready" && (
                    <>
                      {i.doc.kind === "cad" ? (
                        <Badge tone="plain">CAD drawing, catalogued</Badge>
                      ) : (
                        <>
                          <Badge>{i.doc.department}</Badge>
                          <Badge tone="plain">{i.doc.doc_type}</Badge>
                        </>
                      )}
                      <button onClick={() => setSelected(i.doc)} className="link ml-1">
                        Open
                      </button>
                    </>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </SectionCard>
      )}

      {selected && (
        <DocumentDetail key={selected.doc_id} doc={selected} onClose={() => setSelected(null)} />
      )}
    </div>
  );
}
