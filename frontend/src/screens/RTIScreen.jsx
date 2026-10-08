import { useState } from "react";
import { rtiStream } from "../api";
import { Badge, ErrorBox, PageHeader, Spinner, Markdown, DocLink } from "./ui";

// The model sometimes wraps the whole reply in ```markdown … ```.
const stripFences = (t) =>
  t.replace(/^\s*```[a-z]*\n/i, "").replace(/\n?```\s*$/, "");

export default function RTIScreen() {
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function draft(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    // Streamed: the reply is ~700 tokens, half a minute to write, so it
    // appears as it is written rather than after a long spinner.
    let draft = "";
    try {
      await rtiStream(
        { request_text: text.trim() },
        {
          onSources: (m) => setResult({ draft: "", sources: m.sources }),
          onToken: (t) => {
            draft += t;
            setResult((r) => ({ ...r, draft: stripFences(draft) }));
          },
          onDone: (m) =>
            m.note && setResult({ draft: null, sources: [], note: m.note }),
          onError: (err) => setError(err.message),
        },
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <PageHeader title="RTI replies">
        Paste a Right to Information request. Docket finds the relevant records
        and drafts a point-wise reply with citations, as a starting point for
        the Public Information Officer.
      </PageHeader>

      <form onSubmit={draft} className="panel p-2 focus-within:border-brand/40">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={5}
          aria-label="RTI request"
          placeholder="Provide copies of all safety circulars issued in 2026 regarding platform screen doors, and the inspection reports referenced in them."
          className="block w-full resize-y bg-transparent px-3 py-2.5 text-[15px] leading-7 text-ink outline-none placeholder:text-ink/32"
        />
        <div className="flex justify-end px-2 pb-1">
          <button
            type="submit"
            disabled={busy || text.trim().length < 10}
            className="btn btn-primary btn-sm"
          >
            {busy ? "Drafting…" : "Draft reply"}
          </button>
        </div>
      </form>

      <div className="mt-8">
        {error && <ErrorBox message={error} />}
        {busy && !result?.draft && (
          <Spinner label="Finding relevant records and drafting the reply…" />
        )}
      </div>

      {result && (result.draft || !busy) && (
        <div>
          {result.draft ? (
            <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_16rem]">
              <article className="rounded-2xl border border-line bg-surface px-6 py-7 sm:px-10 sm:py-9">
                <div className="mb-6 flex items-center justify-between gap-4">
                  <span className="label">Draft reply</span>
                  <button
                    onClick={() => navigator.clipboard.writeText(result.draft)}
                    disabled={busy}
                    className="btn btn-quiet btn-sm"
                  >
                    Copy text
                  </button>
                </div>
                <Markdown
                  text={result.draft}
                  className="prose-draft max-w-[68ch]"
                />
                <p className="mt-8 border-t border-line pt-4 text-xs text-accent/80">
                  Draft only. The PIO must check it against the original records
                  before it is issued.
                </p>
              </article>
              <aside>
                <div className="label mb-3">Records consulted</div>
                <ol className="space-y-3">
                  {result.sources.map((s) => (
                    <li key={s.n} className="flex gap-3 text-sm">
                      <span className="inline-flex h-5 min-w-5 items-center justify-center rounded bg-brand/15 px-1 text-[11px] font-semibold text-brand">
                        {s.n}
                      </span>
                      <div className="min-w-0">
                        <div className="break-words text-ink/80">
                          <DocLink id={s.doc_id}>{s.filename}</DocLink>
                        </div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {s.department && <Badge>{s.department}</Badge>}
                          {s.doc_type && (
                            <Badge tone="plain">{s.doc_type}</Badge>
                          )}
                        </div>
                      </div>
                    </li>
                  ))}
                </ol>
              </aside>
            </div>
          ) : (
            <div className="panel px-6 py-10 text-center text-sm text-ink/55">
              {result.note ||
                "No records match this request. Try naming the subject or document type more specifically."}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
