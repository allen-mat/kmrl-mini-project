import { useState } from "react";
import { Copy, Check, FileMagnifyingGlass } from "@phosphor-icons/react";
import { api } from "../api";
import { Badge, EmptyState, ErrorBox, PageHeader, Spinner } from "./ui";

export default function RTIScreen() {
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [copied, setCopied] = useState(false);

  async function draft(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    setCopied(false);
    try {
      setResult(await api.rtiDraft(text.trim()));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(result.draft);
      setCopied(true);
    } catch {
      setError("Could not copy. Select the text and copy it instead.");
    }
  }

  return (
    <div>
      <PageHeader title="RTI replies">
        Paste a Right to Information request. Docket finds the relevant records
        and drafts a point-wise reply with citations, for the Public Information
        Officer to check.
      </PageHeader>

      <form onSubmit={draft} className="panel p-4">
        <label htmlFor="rti" className="mb-1.5 block text-[13px] font-medium">
          Request text
        </label>
        <textarea
          id="rti"
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={5}
          placeholder="Provide copies of all safety circulars issued in 2026 regarding platform screen doors, and the inspection reports referenced in them."
          className="field resize-y"
        />
        <div className="mt-3 flex items-center justify-between gap-3">
          <span className="text-[13px] text-ink/60">At least a sentence, so the search has something to go on.</span>
          <button type="submit" disabled={busy || text.trim().length < 10} className="btn btn-primary">
            {busy ? "Drafting…" : "Draft reply"}
          </button>
        </div>
      </form>

      <div className="mt-6">
        {error && <ErrorBox message={error} />}
        {busy && <Spinner label="Finding relevant records and drafting the reply…" />}
      </div>

      {result && !busy &&
        (result.draft ? (
          <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_17rem]">
            <article className="panel">
              <div className="flex items-center justify-between gap-4 border-b border-line px-5 py-3">
                <h2 className="label">Draft reply</h2>
                <button onClick={copy} className="btn btn-sm">
                  {copied ? <Check /> : <Copy />}
                  {copied ? "Copied" : "Copy text"}
                </button>
              </div>
              <div className="prose-draft max-w-[70ch] px-5 py-5">{result.draft}</div>
              <p className="border-t border-line px-5 py-3 text-[13px] text-accent">
                Draft only. Check it against the original records before it is issued.
              </p>
            </article>
            <aside className="panel p-4">
              <h2 className="label mb-3">Records consulted</h2>
              <ol className="space-y-3">
                {result.sources.map((s) => (
                  <li key={s.n} className="flex gap-2.5 text-[13.5px]">
                    <span className="inline-grid h-[18px] min-w-[18px] place-items-center rounded-[5px] bg-brand/12 px-1 font-mono text-[11px] font-semibold text-brand-dark">
                      {s.n}
                    </span>
                    <div className="min-w-0">
                      <div className="font-medium break-words">{s.filename}</div>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {s.department && <Badge>{s.department}</Badge>}
                        {s.doc_type && <Badge tone="plain">{s.doc_type}</Badge>}
                      </div>
                    </div>
                  </li>
                ))}
              </ol>
            </aside>
          </div>
        ) : (
          <div className="panel">
            <EmptyState icon={FileMagnifyingGlass} title="No matching records">
              {result.note ||
                "Try naming the subject or document type more specifically."}
            </EmptyState>
          </div>
        ))}
    </div>
  );
}
