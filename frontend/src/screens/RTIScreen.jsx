import { useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Spinner } from "./ui";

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
    try {
      setResult(await api.rtiDraft(text.trim()));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2 className="mb-1 text-2xl font-bold">RTI response helper</h2>
      <p className="mb-5 text-sm text-ink/60">
        Paste a Right-to-Information request. The system searches the archive
        and drafts a point-wise response with citations — a starting point for
        the Public Information Officer, generated entirely on this machine.
      </p>

      <form onSubmit={draft} className="mb-5">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={4}
          placeholder='e.g. "Provide copies of all safety circulars issued in 2026 regarding platform screen doors, and the inspection reports referenced therein."'
          className="mb-2 w-full rounded-lg border border-ink/15 bg-surface px-4 py-3 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
        />
        <button
          type="submit"
          disabled={busy || text.trim().length < 10}
          className="rounded-lg bg-brand px-6 py-2.5 text-sm font-semibold text-white hover:bg-brand-dark disabled:opacity-40"
        >
          {busy ? "Searching archive & drafting…" : "Draft response"}
        </button>
      </form>

      {error && <ErrorBox message={error} />}
      {busy && <Spinner label="retrieving relevant records, drafting reply…" />}

      {result && !busy && (
        <div className="rounded-xl border border-ink/10 bg-surface p-6 shadow-sm">
          {result.draft ? (
            <>
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-sm font-bold uppercase tracking-wide text-brand">
                  Draft response
                </h3>
                <button
                  onClick={() => navigator.clipboard.writeText(result.draft)}
                  className="rounded-lg border border-ink/15 px-2.5 py-1 text-xs text-ink/60 hover:border-brand hover:text-brand"
                >
                  Copy
                </button>
              </div>
              <pre className="mb-4 whitespace-pre-wrap font-sans text-sm leading-relaxed text-ink/80">
                {result.draft}
              </pre>
              <div className="border-t border-ink/10 pt-3">
                <div className="mb-2 text-[11px] font-bold uppercase tracking-wide text-ink/50">
                  Records consulted
                </div>
                <div className="space-y-1 text-xs">
                  {result.sources.map((s) => (
                    <div key={s.n}>
                      <span className="mr-1 rounded bg-brand/10 px-1.5 py-0.5 font-bold text-brand">
                        {s.n}
                      </span>
                      <span className="font-semibold">{s.filename}</span>{" "}
                      {s.department && <Badge>{s.department}</Badge>}{" "}
                      {s.doc_type && <Badge tone="amber">{s.doc_type}</Badge>}
                    </div>
                  ))}
                </div>
              </div>
              <p className="mt-3 text-[11px] text-ink/40">
                Draft only — the PIO must verify against original records
                before issue.
              </p>
            </>
          ) : (
            <p className="text-sm text-ink/60">
              {result.note || "No relevant records found."}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
