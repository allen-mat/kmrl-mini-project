import { useEffect, useRef, useState } from "react";
import { api, askStream } from "../api";
import { Badge, ErrorBox } from "./ui";

// Renders "…text [1] more [2]…" with the [n] citations as styled chips.
function AnswerText({ text }) {
  const parts = text.split(/(\[\d+\])/g);
  return (
    <div className="whitespace-pre-wrap text-sm leading-relaxed text-ink/80">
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
    </div>
  );
}

function Sources({ sources }) {
  const [open, setOpen] = useState(false);
  if (!sources?.length) return null;
  return (
    <div className="mt-3 border-t border-ink/10 pt-2">
      <button
        onClick={() => setOpen((v) => !v)}
        className="text-[11px] font-bold uppercase tracking-wide text-ink/50 hover:text-brand"
      >
        {open ? "▾" : "▸"} {sources.length} source
        {sources.length > 1 ? "s" : ""}
      </button>
      {open && (
        <div className="mt-2 space-y-2">
          {sources.map((s) => (
            <div key={s.n} className="flex items-start gap-2 text-xs">
              <span className="mt-0.5 shrink-0 rounded bg-brand/10 px-1.5 py-0.5 font-bold text-brand">
                {s.n}
              </span>
              <div className="min-w-0">
                <span className="font-semibold">{s.filename}</span>{" "}
                {s.department && <Badge>{s.department}</Badge>}{" "}
                {s.doc_type && <Badge tone="amber">{s.doc_type}</Badge>}
                <div className="mt-0.5 truncate text-ink/50">{s.snippet}…</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

const EXAMPLES = [
  "What safety issues were reported around platform doors?",
  "Which invoices are pending approval?",
  "Summarize recent maintenance findings",
];

export default function AskScreen() {
  const [convs, setConvs] = useState([]);
  const [convId, setConvId] = useState(null);
  const [messages, setMessages] = useState([]); // {role, content, sources}
  const [question, setQuestion] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState(null);
  const bottomRef = useRef(null);

  const refreshConvs = () =>
    api.conversations().then((r) => setConvs(r.conversations)).catch(() => {});

  useEffect(() => {
    refreshConvs();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function openConversation(id) {
    setError(null);
    try {
      const r = await api.conversation(id);
      setConvId(id);
      setMessages(r.messages);
    } catch (e) {
      setError(e.message);
    }
  }

  function newChat() {
    setConvId(null);
    setMessages([]);
    setError(null);
  }

  async function removeConversation(id) {
    await api.deleteConversation(id).catch(() => {});
    if (id === convId) newChat();
    refreshConvs();
  }

  async function send(value) {
    const q = (value ?? question).trim();
    if (!q || streaming) return;
    setQuestion("");
    setError(null);
    setStreaming(true);
    setMessages((m) => [
      ...m,
      { role: "user", content: q },
      { role: "assistant", content: "", sources: null, pending: true },
    ]);

    const patchLast = (fn) =>
      setMessages((m) => {
        const copy = [...m];
        copy[copy.length - 1] = fn(copy[copy.length - 1]);
        return copy;
      });

    try {
      await askStream(
        { question: q, conversation_id: convId },
        {
          onSources: (msg) => {
            setConvId(msg.conversation_id);
            patchLast((last) => ({ ...last, sources: msg.sources }));
          },
          onToken: (text) =>
            patchLast((last) => ({ ...last, content: last.content + text })),
          onError: (e) => setError(e.message),
        },
      );
    } catch (e) {
      setError(e.message);
      setMessages((m) => m.slice(0, -1)); // drop the empty assistant bubble
    } finally {
      patchLast((last) => ({ ...last, pending: false }));
      setStreaming(false);
      refreshConvs();
    }
  }

  return (
    <div className="flex gap-6">
      {/* conversation history */}
      <aside className="hidden w-52 shrink-0 md:block">
        <button
          onClick={newChat}
          className="mb-3 w-full rounded-lg border border-brand px-3 py-2 text-sm font-semibold text-brand hover:bg-brand/5"
        >
          + New chat
        </button>
        <div className="space-y-1">
          {convs.map((c) => (
            <div
              key={c.id}
              className={`group flex items-center rounded-lg text-left text-xs ${
                c.id === convId ? "bg-brand/10 text-brand" : "text-ink/70 hover:bg-ink/5"
              }`}
            >
              <button
                onClick={() => openConversation(c.id)}
                className="min-w-0 flex-1 truncate px-3 py-2"
                title={c.title}
              >
                {c.title}
              </button>
              <button
                onClick={() => removeConversation(c.id)}
                title="Delete conversation"
                className="hidden pr-2 text-ink/40 hover:text-red-500 group-hover:block"
              >
                ×
              </button>
            </div>
          ))}
        </div>
      </aside>

      {/* thread */}
      <div className="min-w-0 flex-1">
        <h2 className="mb-1 text-2xl font-bold">Ask the archive</h2>
        <p className="mb-4 text-sm text-ink/60">
          Follow-up questions welcome — the assistant remembers the thread.
          Answers come only from indexed documents, with citations.
        </p>

        {error && <ErrorBox message={error} />}

        <div className="mb-4 space-y-3">
          {messages.length === 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-ink/40">Try:</span>
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  onClick={() => send(ex)}
                  className="rounded-full border border-ink/15 bg-surface px-3 py-1 text-xs text-ink/70 hover:border-brand hover:text-brand"
                >
                  {ex}
                </button>
              ))}
            </div>
          )}
          {messages.map((m, i) =>
            m.role === "user" ? (
              <div key={i} className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-brand px-4 py-2.5 text-sm text-white">
                  {m.content}
                </div>
              </div>
            ) : (
              <div
                key={i}
                className="rounded-2xl rounded-bl-sm border border-ink/10 bg-surface px-4 py-3 shadow-sm"
              >
                {m.content ? (
                  <AnswerText text={m.content} />
                ) : (
                  <span className="text-sm text-ink/40">
                    retrieving passages, thinking…
                  </span>
                )}
                {m.pending && m.content && (
                  <span className="ml-1 inline-block h-3.5 w-1.5 animate-pulse bg-brand align-text-bottom" />
                )}
                <Sources sources={m.sources} />
              </div>
            ),
          )}
          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
          className="flex gap-2"
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={
              messages.length
                ? "Ask a follow-up…"
                : 'e.g. "what did the last safety audit flag?"'
            }
            className="flex-1 rounded-lg border border-ink/15 bg-surface px-4 py-3 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
          />
          <button
            type="submit"
            disabled={streaming || !question.trim()}
            className="rounded-lg bg-brand px-6 py-3 text-sm font-semibold text-white hover:bg-brand-dark disabled:opacity-40"
          >
            {streaming ? "…" : "Ask"}
          </button>
        </form>
      </div>
    </div>
  );
}
