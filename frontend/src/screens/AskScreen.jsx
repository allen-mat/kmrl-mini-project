import { useEffect, useRef, useState } from "react";
import { api, askStream } from "../api";
import { Badge, ErrorBox, Mono, PageHeader, SectionCard } from "./ui";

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
    <div className="mt-4 border-t border-ink/8 pt-3">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="text-[11px] font-bold uppercase tracking-[0.18em] text-ink/48 hover:text-brand"
      >
        {open ? "Hide" : "Show"} {sources.length} source
        {sources.length > 1 ? "s" : ""}
      </button>
      {open && (
        <div className="mt-2 space-y-2">
          {sources.map((s) => (
            <div
              key={s.n}
              className="rounded-2xl border border-ink/8 bg-paper/70 px-3 py-3 text-xs"
            >
              <div className="flex items-start gap-2">
                <span className="mt-0.5 shrink-0 rounded-full bg-brand/10 px-2 py-0.5 font-bold text-brand">
                {s.n}
                </span>
                <div className="min-w-0">
                  <div className="font-semibold">{s.filename}</div>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {s.department && <Badge>{s.department}</Badge>}
                    {s.doc_type && <Badge tone="amber">{s.doc_type}</Badge>}
                  </div>
                  <div className="mt-2 text-ink/52">{s.snippet}…</div>
                </div>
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
  "Are there any invoices due, and when?",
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
    let failed = false;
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
      failed = true;
      setError(e.message);
      setMessages((m) => m.slice(0, -1)); // drop the empty assistant bubble
    } finally {
      if (!failed) {
        patchLast((last) => ({ ...last, pending: false }));
      }
      setStreaming(false);
      refreshConvs();
    }
  }

  return (
    <div>
      <PageHeader title="Ask the archive" eyebrow="Grounded Q&A">
        Follow-up questions welcome — the assistant remembers the thread.
        Answers come only from indexed documents, with citations.
      </PageHeader>

      {error && <ErrorBox message={error} />}

      <div className="grid gap-5 xl:grid-cols-[280px_minmax(0,1fr)]">
        <SectionCard
          title="Conversation registry"
          eyebrow="Threads"
          description="Reopen earlier questions or start a fresh thread."
          className="self-start xl:sticky xl:top-6"
        >
          <button
            onClick={newChat}
            className="w-full rounded-2xl border border-brand px-4 py-3 text-sm font-semibold text-brand hover:bg-brand/5"
          >
            Start new chat
          </button>
          <div className="mt-4 space-y-2 xl:max-h-[34rem] xl:overflow-y-auto xl:pr-1">
            {convs.length === 0 && (
              <div className="rounded-2xl border border-ink/8 bg-paper/65 px-4 py-3 text-sm text-ink/54">
                No saved conversations yet.
              </div>
            )}
            {convs.map((c) => (
              <div
                key={c.id}
                className={`group rounded-2xl border px-3 py-3 transition ${
                  c.id === convId
                    ? "border-brand/24 bg-brand/8"
                    : "border-ink/8 bg-paper/70 hover:border-brand/18 hover:bg-brand/4"
                }`}
              >
                <div className="flex items-start gap-2">
                  <button
                    onClick={() => openConversation(c.id)}
                    className="min-w-0 flex-1 text-left"
                    title={c.title}
                  >
                    <div className="text-[11px] font-semibold uppercase tracking-[0.18em] text-ink/42">
                      Thread
                    </div>
                    <div className="mt-1 truncate text-sm font-semibold">
                      {c.title}
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => removeConversation(c.id)}
                    title="Delete conversation"
                    className="rounded-full px-2 py-1 text-ink/38 hover:bg-red-50 hover:text-red-500"
                  >
                    ×
                  </button>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>

        <div className="surface-panel rounded-[2rem] p-4 sm:p-5">
          <div className="flex flex-wrap items-center gap-2 border-b border-ink/8 pb-4">
            <Badge>Local retrieval only</Badge>
            <Badge tone="plain">Citations required</Badge>
            <Badge tone="amber">
              {streaming ? "Generating reply" : convId ? "Existing thread" : "New thread"}
            </Badge>
            {convId && (
              <Mono className="text-xs text-ink/44">
                {convId.slice(0, 8)}
              </Mono>
            )}
          </div>

          <div className="mt-4 min-h-[24rem]">
            {messages.length === 0 && (
              <div className="rounded-[1.75rem] border border-dashed border-brand/25 bg-brand/4 px-5 py-8 text-center">
                <div className="text-[11px] font-semibold uppercase tracking-[0.18em] text-ink/42">
                  Start with a grounded question
                </div>
                <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-ink/58">
                  The assistant searches indexed passages, drafts an answer from
                  those passages, and cites the supporting records inline.
                </p>
                <div className="mt-5 flex flex-wrap justify-center gap-2">
                  {EXAMPLES.map((ex) => (
                    <button
                      key={ex}
                      type="button"
                      onClick={() => send(ex)}
                      className="rounded-full border border-ink/10 bg-paper/80 px-3 py-1.5 text-xs text-ink/68 hover:border-brand hover:text-brand"
                    >
                      {ex}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="space-y-4">
              {messages.map((m, i) =>
                m.role === "user" ? (
                  <div key={i} className="flex justify-end">
                    <div className="max-w-[88%] rounded-[1.6rem] rounded-br-md bg-brand px-4 py-3 text-sm leading-6 text-white shadow-[0_12px_30px_rgba(13,110,99,0.18)]">
                      {m.content}
                    </div>
                  </div>
                ) : (
                  <div
                    key={i}
                    className="rounded-[1.6rem] rounded-bl-md border border-ink/8 bg-paper/72 px-4 py-4 shadow-[0_10px_24px_rgba(12,38,32,0.05)]"
                  >
                    <div className="mb-2 text-[11px] font-semibold uppercase tracking-[0.18em] text-ink/42">
                      Grounded answer
                    </div>
                    {m.content ? (
                      <AnswerText text={m.content} />
                    ) : (
                      <span className="text-sm text-ink/42">
                        retrieving passages, drafting reply…
                      </span>
                    )}
                    {m.pending && m.content && (
                      <span className="ml-1 inline-block h-3.5 w-1.5 animate-pulse bg-brand align-text-bottom" />
                    )}
                    <Sources sources={m.sources} />
                  </div>
                ),
              )}
            </div>
            <div ref={bottomRef} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
            className="mt-5 border-t border-ink/8 pt-4"
          >
            <label className="mb-2 block text-xs font-semibold uppercase tracking-[0.18em] text-ink/42">
              Question
            </label>
            <div className="flex flex-col gap-3 sm:flex-row">
              <textarea
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                    e.preventDefault();
                    send();
                  }
                }}
                rows={3}
                placeholder={
                  messages.length
                    ? "Ask a follow-up question..."
                    : 'e.g. "what did the last safety audit flag?"'
                }
                className="min-h-[7rem] flex-1 rounded-2xl border border-ink/12 bg-paper/80 px-4 py-3 text-sm leading-6 outline-none transition focus:border-brand focus:ring-2 focus:ring-brand/15"
              />
              <div className="flex flex-col justify-between gap-3 sm:w-44">
                <button
                  type="submit"
                  disabled={streaming || !question.trim()}
                  className="rounded-2xl bg-brand px-6 py-3 text-sm font-semibold text-white hover:bg-brand-dark disabled:opacity-40"
                >
                  {streaming ? "Working…" : "Ask archive"}
                </button>
                <div className="text-xs leading-5 text-ink/42">
                  Use <Mono>Cmd/Ctrl + Enter</Mono> to send quickly.
                </div>
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
