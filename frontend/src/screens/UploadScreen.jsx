import { useEffect, useMemo, useRef, useState } from "react";
import { api, uploadWithProgress } from "../api";
import { fmtMs, useActivity } from "../activityState";
import { LogConsole, PipelineSteps } from "./activityUi";
import { Badge, ErrorBox, PageHeader, SectionCard } from "./ui";

const POLL_MS = 2000;
const PARALLEL_UPLOADS = 3;

const STAGE_TEXT = {
  queued: "Waiting its turn",
  convert: "Reading the file",
  index: "Indexing for search",
  classify: "Classifying",
  summarize: "Writing the summary",
};

// The upload endpoint returns immediately; the full record arrives later via
// GET /documents/{id}. Map that flat store row to the shape the cards render.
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

function fmtSize(n) {
  if (n == null) return "";
  if (n >= 1048576) return `${(n / 1048576).toFixed(1)} MB`;
  if (n >= 1024) return `${Math.round(n / 1024)} KB`;
  return `${n} bytes`;
}

// Run `fn` over `items` with at most `limit` in flight.
async function pool(items, limit, fn) {
  const queue = [...items];
  const workers = Array.from({ length: Math.min(limit, queue.length) }, async () => {
    while (queue.length) await fn(queue.shift());
  });
  await Promise.all(workers);
}

export default function UploadScreen() {
  // {key, filename, size, phase: 'uploading'|'processing'|'ready'|'error',
  //  progress, doc_id?, reused?, record?, error?}
  const [items, setItems] = useState([]);
  const [error, setError] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const [openLog, setOpenLog] = useState(null);
  const [limits, setLimits] = useState(null);
  useEffect(() => {
    api.uploadLimits().then(setLimits).catch(() => {});
  }, []);
  const inputRef = useRef(null);
  const activity = useActivity();

  const patch = (key, changes) =>
    setItems((xs) => xs.map((i) => (i.key === key ? { ...i, ...changes } : i)));

  // Checked here first so a file the server would refuse isn't uploaded at
  // all (a 1 GB file would otherwise transfer completely before the 413).
  function rejectReason(file) {
    if (!limits) return null;
    const ext = (file.name.match(/\.[^.]+$/) || [""])[0].toLowerCase();
    if (!limits.extensions.includes(ext)) return `Unsupported format: ${ext || file.name}`;
    if (file.size === 0) return "File is empty";
    if (file.size > limits.max_mb * 1048576) return `File is larger than ${limits.max_mb} MB`;
    return null;
  }

  async function handleFiles(fileList) {
    const files = Array.from(fileList || []).filter(Boolean);
    if (!files.length) return;
    setError(null);
    const batch = files.map((f, n) => ({
      key: `${Date.now()}-${n}-${f.name}`,
      file: f,
      reject: rejectReason(f),
    }));
    setItems((xs) => [
      ...batch.map(({ key, file, reject }) => ({
        key,
        filename: file.name,
        size: file.size,
        phase: reject ? "error" : "uploading",
        error: reject || undefined,
        progress: 0,
      })),
      ...xs,
    ]);
    const toSend = batch.filter((b) => !b.reject);
    await pool(toSend, PARALLEL_UPLOADS, async ({ key, file }) => {
      try {
        const res = await uploadWithProgress(file, (p) =>
          patch(key, { progress: p })
        );
        patch(key, {
          doc_id: res.doc_id,
          phase: res.status === "ready" ? "ready" : "processing",
          reused: !!res.reused,
          progress: 1,
        });
      } catch (err) {
        patch(key, { phase: "error", error: err.message });
      }
    });
  }

  const jobsById = useMemo(() => {
    const m = {};
    for (const j of activity?.jobs || []) m[j.doc_id] = j;
    return m;
  }, [activity?.jobs]);

  // Follow processing items: the live job feed says when they finish; without
  // it (connection down) fall back to polling the document.
  useEffect(() => {
    const live = activity?.connected;
    for (const i of items) {
      if (i.phase !== "processing") continue;
      const job = jobsById[i.doc_id];
      if (job?.status === "error")
        patch(i.key, { phase: "error", error: job.error });
      // searchable as soon as it is indexed; the summary follows
      else if (job?.status === "ready" || job?.status === "enriching")
        patch(i.key, { phase: "ready" });
    }
    const unfollowed = (i) =>
      i.phase === "processing" && (!live || !jobsById[i.doc_id]);
    if (!items.some(unfollowed)) return undefined;
    const t = setInterval(async () => {
      for (const i of items) {
        if (!unfollowed(i)) continue;
        try {
          const doc = await api.document(i.doc_id);
          if (doc.status === "ready") patch(i.key, { phase: "ready" });
          if (doc.status === "error")
            patch(i.key, { phase: "error", error: doc.error });
        } catch {
          /* transient — keep polling */
        }
      }
    }, POLL_MS);
    return () => clearInterval(t);
  }, [items, jobsById, activity?.connected]);

  // Fetch each ready document's record, again once it is classified (for
  // the badges) and once more when its summary has been written.
  useEffect(() => {
    for (const i of items) {
      if (i.phase !== "ready" || i.fetching) continue;
      const job = jobsById[i.doc_id];
      const summarized = job?.status !== "enriching";
      const classified = summarized || job?.stages?.classify?.ms != null;
      const need =
        !i.record ||
        (i.record.kind !== "cad" &&
          ((classified && !i.record.classification?.department) ||
            (summarized && !i.recordFinal)));
      if (!need) continue;
      patch(i.key, { fetching: true });
      api
        .document(i.doc_id)
        .then((doc) =>
          patch(i.key, {
            record: toRecord(doc),
            recordFinal: summarized,
            fetching: false,
          })
        )
        .catch(() => {}); // badges are a nicety; the row already says Ready
    }
  }, [items, jobsById]);

  const inFlight = items.filter(
    (i) => i.phase === "uploading" || i.phase === "processing"
  ).length;
  const ready = items.filter((i) => i.phase === "ready").length;
  const failed = items.filter((i) => i.phase === "error").length;
  const summarizing = items.filter(
    (i) => i.phase === "ready" && jobsById[i.doc_id]?.status === "enriching"
  ).length;
  const record =
    items.find((i) => i.record && (i.record.kind === "cad" || i.record.summary.summary))
      ?.record ?? null;

  const filenames = useMemo(() => {
    const m = {};
    for (const j of activity?.jobs || []) m[j.doc_id] = j.filename;
    for (const i of items) if (i.doc_id) m[i.doc_id] = i.filename;
    return m;
  }, [activity?.jobs, items]);

  const pipelineEvents = useMemo(
    () =>
      (activity?.events || []).filter(
        (e) =>
          e.doc_id ||
          ["upload", "pipeline", "convert", "inbox", "organize"].includes(e.source)
      ),
    [activity?.events]
  );

  return (
    <div>
      <PageHeader title="Upload">
        Files are accepted straight away and processed in the background on
        this machine. Each one is searchable and askable as soon as it is
        read, usually within seconds even for long reports; its labels,
        summary and deadlines follow.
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
        className={`flex cursor-pointer flex-col items-center rounded-2xl border border-dashed px-6 py-14 text-center transition-colors ${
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
          accept={limits?.extensions.join(",") || undefined}
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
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
          Several at once is fine. A file already in the archive is recognised
          instantly and not processed twice.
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
            <span className="flex items-center gap-3 text-[13px] text-ink/50">
              <span>
                {ready} of {items.length} searchable
              </span>
              {summarizing > 0 && (
                <span className="text-ink/45">
                  {summarizing} summar{summarizing === 1 ? "y" : "ies"} in progress
                </span>
              )}
              {failed > 0 && <span className="text-danger">{failed} failed</span>}
              {inFlight > 0 && (
                <span className="inline-flex items-center gap-1.5 text-accent">
                  <span className="live-dot" data-busy="true" />
                  {inFlight} in progress
                </span>
              )}
            </span>
          }
        >
          <ul className="divide-y divide-line">
            {items.map((i) => (
              <UploadRow
                key={i.key}
                item={i}
                job={i.doc_id ? jobsById[i.doc_id] : null}
                events={activity?.events || []}
                logOpen={openLog === i.key}
                onToggleLog={() => setOpenLog(openLog === i.key ? null : i.key)}
                hasActivity={!!activity}
              />
            ))}
          </ul>
        </SectionCard>
      )}

      {activity && (
        <SectionCard
          flush
          className="mt-6"
          title="Live log"
          description="Uploads, inbox pick-ups and every pipeline step, as they happen."
          actions={
            <span className="inline-flex items-center gap-2 text-[13px] text-ink/50">
              <span
                className="live-dot"
                data-off={!activity.connected}
                data-busy={activity.busy}
              />
              {!activity.connected
                ? "Reconnecting…"
                : activity.busy
                  ? "Processing"
                  : "Idle"}
            </span>
          }
        >
          <LogConsole
            events={pipelineEvents}
            filenames={filenames}
            height="20rem"
            emptyText="Waiting for activity. Drop a file above to see each step logged here."
          />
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

function UploadRow({ item: i, job, events, logOpen, onToggleLog, hasActivity }) {
  let status;
  if (i.phase === "uploading")
    status = (
      <span className="text-ink/55">
        Uploading {Math.round((i.progress || 0) * 100)}%
      </span>
    );
  else if (i.phase === "error")
    status = <span className="text-danger">Failed: {i.error || "unknown error"}</span>;
  else if (i.phase === "ready" && (i.reused || job?.reused))
    status = <span className="text-ink/55">Already in the archive</span>;
  else if (i.phase === "ready" && job?.status === "enriching")
    status = (
      <span className="text-ink/55">
        Searchable{job.usable_ms ? ` in ${fmtMs(job.usable_ms)}` : ""}
        <span className="text-accent">
          {" · "}
          {job.stage === "summarize"
            ? "writing the summary…"
            : job.stages?.classify?.ms != null
              ? "summary queued"
              : "classifying…"}
        </span>
      </span>
    );
  else if (i.phase === "ready")
    status = (
      <span className="text-ink/55">
        Ready
        {job?.usable_ms ? `, searchable in ${fmtMs(job.usable_ms)}` : ""}
        {job?.elapsed_ms ? `, summary done at ${fmtMs(job.elapsed_ms)}` : ""}
      </span>
    );
  else if (job?.status === "queued")
    status = (
      <span className="text-accent">
        {job.queue_position > 1
          ? `Queued, ${job.queue_position - 1} ahead`
          : "Queued, next up"}
      </span>
    );
  else
    status = (
      <span className="text-accent">
        {STAGE_TEXT[job?.stage] || "Processing"}…
      </span>
    );

  const showSteps = job && i.phase !== "uploading" && !(i.reused || job.reused);
  const logCount = i.doc_id ? events.filter((e) => e.doc_id === i.doc_id).length : 0;

  return (
    <li className="px-5 py-4 text-sm sm:px-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="truncate text-ink/90">{i.filename}</div>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-3 text-[13px]">
            <span className="text-ink/40">{fmtSize(i.size)}</span>
            {status}
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-1.5">
          {i.record?.kind === "cad" && <Badge tone="amber">CAD drawing, catalogued</Badge>}
          {i.record?.kind === "document" && i.record.classification.department && (
            <>
              <Badge>{i.record.classification.department}</Badge>
              <Badge tone="plain">{i.record.classification.doc_type}</Badge>
            </>
          )}
          {hasActivity && logCount > 0 && (
            <button
              onClick={onToggleLog}
              aria-expanded={logOpen}
              className="btn btn-quiet btn-sm ml-1"
            >
              {logOpen ? "Hide log" : `Log (${logCount})`}
            </button>
          )}
        </div>
      </div>

      {i.phase === "uploading" && (
        <div className="mt-3 h-[3px] overflow-hidden rounded-full bg-ink/8">
          <div
            className="h-full rounded-full bg-brand transition-[width] duration-200"
            style={{ width: `${Math.round((i.progress || 0) * 100)}%` }}
          />
        </div>
      )}

      {showSteps && (
        <div className="mt-4 max-w-2xl">
          <PipelineSteps job={job} />
        </div>
      )}

      {logOpen && (
        <div className="mt-4 overflow-hidden rounded-lg border border-line">
          <LogConsole events={events} docId={i.doc_id} compact height="14rem" />
        </div>
      )}
    </li>
  );
}
