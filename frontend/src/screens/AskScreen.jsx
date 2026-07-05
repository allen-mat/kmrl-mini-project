import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Spinner } from "./ui";

// Renders "…text [1] more [2]…" with the [n] citations as styled chips.
function AnswerText({ text }) {
  const parts = text.split(/(\[\d+\])/g);
  return (
    <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink/80">
      {parts.map((p, i) => {
        const m = p.match(/^\[(\d+)\]$/);
        return m ? (
          <sup
            key={i}
            className="mx-0.5 rounded bg-brand/10 px-1 py-0.5 text-[10px] font-bold text-brand"
          >
            {m[1]}
          </sup>
        ) : (
          <span key={i}>{p}</span>
        );
      })}
    </p>
  );
}

const EXAMPLES = [
  "What safety issues were reported around platform doors?",
  "Which invoices are pending approval?",
  "Summarize recent maintenance findings on rolling stock",
];

export default function AskScreen() {
  const [question, setQuestion] = useState("");
  const [dept, setDept] = useState("");
  const [taxonomy, setTaxonomy] = useState(null);
  const [history, setHistory] = useState([]); // [{question, answer, sources}]
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.documents().then(setTaxonomy).catch(() => {});
  }, []);

  async function doAsk(value) {
    const q = (value ?? question).trim();
    if (!q || loading) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.ask(q, { department: dept || undefined });
      setHistory((h) => [{ question: q, ...res }, ...h]);
      setQuestion("");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <h2 className="mb-1 text-2xl font-bold">Ask the archive</h2>
      <p className="mb-5 text-sm text-ink/60">
        A question in, an answer out — synthesized by the local LLM from the
        indexed documents only, with citations you can check.
      </p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          doAsk();
        }}
        className="mb-4 flex gap-2"
      >
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder='e.g. "what did the last safety audit flag?"'
          className="flex-1 rounded-lg border border-ink/15 bg-surface px-4 py-3 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
        />
        <select
          value={dept}
          onChange={(e) => setDept(e.target.value)}
          className="rounded-lg border border-ink/15 bg-surface px-3 py-3 text-sm"
        >
          <option value="">All departments</option>
          {taxonomy?.departments?.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="rounded-lg bg-brand px-6 py-3 text-sm font-semibold text-white hover:bg-brand-dark disabled:opacity-40"
        >
          {loading ? "Thinking…" : "Ask"}
        </button>
      </form>

      {history.length === 0 && !loading && (
        <div className="mb-6 flex flex-wrap items-center gap-2">
          <span className="text-xs text-ink/40">Try:</span>
          {EXAMPLES.map((ex) => (
            <button
              key={ex}
              onClick={() => {
                setQuestion(ex);
                doAsk(ex);
              }}
              className="rounded-full border border-ink/15 bg-surface px-3 py-1 text-xs text-ink/70 hover:border-brand hover:text-brand"
            >
              {ex}
            </button>
          ))}
        </div>
      )}

      {error && <ErrorBox message={error} />}
      {loading && (
        <Spinner label="retrieving passages, generating a grounded answer…" />
      )}

      <div className="space-y-5">
        {history.map((item, idx) => (
          <div
            key={idx}
            className="rounded-xl border border-ink/10 bg-surface p-5 shadow-sm"
          >
            <div className="mb-2 text-sm font-semibold text-brand">
              {item.question}
            </div>
            {item.answer ? (
              <AnswerText text={item.answer} />
            ) : (
              <p className="text-sm text-ink/60">
                {item.note || "No answer available."}
              </p>
            )}
            {item.sources?.length > 0 && (
              <div className="mt-4 border-t border-ink/10 pt-3">
                <div className="mb-2 text-[11px] font-bold uppercase tracking-wide text-ink/50">
                  Sources
                </div>
                <div className="space-y-2">
                  {item.sources.map((s) => (
                    <div key={s.n} className="flex items-start gap-2 text-xs">
                      <span className="mt-0.5 shrink-0 rounded bg-brand/10 px-1.5 py-0.5 font-bold text-brand">
                        {s.n}
                      </span>
                      <div className="min-w-0">
                        <span className="font-semibold">{s.filename}</span>{" "}
                        {s.department && <Badge>{s.department}</Badge>}{" "}
                        {s.doc_type && <Badge tone="amber">{s.doc_type}</Badge>}
                        <div className="mt-0.5 truncate text-ink/50">
                          {s.snippet}…
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
