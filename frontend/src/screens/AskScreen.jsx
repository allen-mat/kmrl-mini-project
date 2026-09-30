import { useEffect, useRef, useState } from "react";
import { ChatsCircle, PaperPlaneRight, Plus, Trash } from "@phosphor-icons/react";
import { api, askStream } from "../api";
import { Badge, ErrorBox, PageHeader } from "./ui";

function Cite({ n }) {
  return (
    <span className="mx-0.5 inline-grid h-[18px] min-w-[18px] place-items-center rounded-[5px] bg-brand/12 px-1 align-[1px] font-mono text-[11px] font-semibold text-brand-dark">
      {n}
    </span>
  );
}

// Renders "…text [1] more [2]…" with the [n] citations as small markers.
function AnswerText({ text }) {
  const parts = text.split(/(\[\d+\])/g);
  return (
    <div className="max-w-[78ch] whitespace-pre-wrap leading-relaxed">
      {parts.map((p, i) => {
        const m = p.match(/^\[(\d+)\]$/);
        return m ? <Cite key={i} n={m[1]} /> : <span key={i}>{p}</span>;
      })}
    </div>
  );
}

// Sources are listed under every answer, always visible: they are the point.
function Sources({ sources }) {
  const [openN, setOpenN] = useState(null);
  if (!sources?.length) return null;
  return (
    <ol className="mt-3 max-w-[78ch] divide-y divide-line rounded-lg border border-line">
      {sources.map((s) => (
        <li key={s.n}>
          <button
            type="button"
            onClick={() => setOpenN(openN === s.n ? null : s.n)}
            aria-expanded={openN === s.n}
            className="flex w-full items-center gap-2.5 px-3 py-2 text-left text-[13px] hover:bg-raised/50"
          >
            <Cite n={s.n} />
            <span className="min-w-0 flex-1 truncate font-medium">{s.filename}</span>
            {s.department && <Badge tone="plain">{s.department}</Badge>}
          </button>
          {openN === s.n && s.snippet && (
            <p className="px-3 pb-2.5 pl-10 text-[13px] text-ink/65">{s.snippet}…</p>
          )}
        </li>
      ))}
    </ol>
  );
}

const EXAMPLES = [
  "What safety issues were reported around platform doors?",
  "Are there any invoices due, and when?",
  "Summarise recent maintenance findings",
];

export default function AskScreen() {
  const [convs, setConvs] = useState([]);
  const [convId, setConvId] = useState(null);
  const [messages, setMessages] = useState([]); // {role, content, sources}
  const [question, setQuestion] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState(null);
  const scrollRef = useRef(null);

  const refreshConvs = () =>
    api.conversations().then((r) => setConvs(r.conversations)).catch(() => {});

  useEffect(() => {
    refreshConvs();
  }, []);

  // Keep the newest message in view inside the chat panel.
  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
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
      <PageHeader
        title="Ask"
        actions={
          <button onClick={newChat} className="btn">
            <Plus />
            New chat
          </button>
        }
      >
        Answers come only from your documents, with the sources listed under
        each reply. Follow-up questions keep the context.
      </PageHeader>

      {error && <ErrorBox message={error} />}

      <div className="grid items-start gap-5 lg:grid-cols-[250px_minmax(0,1fr)]">
        <aside className="panel p-2 lg:sticky lg:top-8">
          <div className="px-2.5 pt-1.5 pb-1 text-xs text-ink/50">History</div>
          {convs.length === 0 && (
            <p className="px-2.5 pb-2 text-[13px] text-ink/55">
              Your past chats will appear here.
            </p>
          )}
          <div className="max-h-[26rem] space-y-0.5 overflow-y-auto">
            {convs.map((c) => (
              <div
                key={c.id}
                className={`group flex items-center rounded-lg transition-colors ${
                  c.id === convId ? "bg-brand/10" : "hover:bg-raised"
                }`}
              >
                <button
                  onClick={() => openConversation(c.id)}
                  title={c.title}
                  className={`min-w-0 flex-1 truncate px-2.5 py-2 text-left text-[13.5px] ${
                    c.id === convId ? "font-medium text-brand-dark" : ""
                  }`}
                >
                  {c.title}
                </button>
                <button
                  type="button"
                  onClick={() => removeConversation(c.id)}
                  aria-label={`Delete chat: ${c.title}`}
                  title="Delete chat"
                  className="btn btn-icon mr-0.5 h-7 w-7 opacity-0 group-hover:opacity-100 hover:text-danger focus:opacity-100"
                >
                  <Trash size={15} />
                </button>
              </div>
            ))}
          </div>
        </aside>

        <div className="panel flex h-[calc(100dvh-13rem)] min-h-[30rem] flex-col">
          <div ref={scrollRef} className="flex-1 overflow-y-auto px-5 py-6 sm:px-7">
            {messages.length === 0 && (
              <div className="flex h-full flex-col items-center justify-center text-center">
                <span className="grid h-11 w-11 place-items-center rounded-xl bg-raised text-ink/55">
                  <ChatsCircle size={22} />
                </span>
                <div className="mt-3 font-medium">What would you like to know?</div>
                <p className="mt-1 text-sm text-ink/60">Try one of these, or type your own below.</p>
                <div className="mt-5 flex max-w-xl flex-wrap justify-center gap-2">
                  {EXAMPLES.map((ex) => (
                    <button
                      key={ex}
                      type="button"
                      onClick={() => send(ex)}
                      className="rounded-lg border border-line px-3 py-2 text-[13px] text-ink/75 transition-colors hover:border-line-strong hover:bg-raised hover:text-ink"
                    >
                      {ex}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="space-y-6">
              {messages.map((m, i) =>
                m.role === "user" ? (
                  <div key={i} className="flex justify-end">
                    <div className="max-w-[75%] rounded-xl rounded-br-sm bg-brand/10 px-3.5 py-2.5">
                      {m.content}
                    </div>
                  </div>
                ) : (
                  <div key={i}>
                    {m.content ? (
                      <AnswerText text={m.content} />
                    ) : (
                      <div className="flex items-center gap-2 text-sm text-ink/55">
                        <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-brand/25 border-t-brand" />
                        Reading the relevant documents…
                      </div>
                    )}
                    {m.pending && m.content && (
                      <span className="ml-0.5 inline-block h-4 w-[3px] animate-pulse bg-brand align-text-bottom" />
                    )}
                    <Sources sources={m.sources} />
                  </div>
                ),
              )}
            </div>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
            className="border-t border-line p-3"
          >
            <div className="flex items-end gap-2">
              <textarea
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                    e.preventDefault();
                    send();
                  }
                }}
                rows={1}
                aria-label="Question"
                placeholder={messages.length ? "Ask a follow-up question" : "What did the last safety audit flag?"}
                className="field max-h-40 min-h-10 resize-y"
              />
              <button
                type="submit"
                disabled={streaming || !question.trim()}
                className="btn btn-primary"
              >
                <PaperPlaneRight />
                {streaming ? "Answering…" : "Send"}
              </button>
            </div>
            <div className="mt-1.5 text-xs text-ink/50">
              Press <kbd className="kbd">Ctrl</kbd> <kbd className="kbd">Enter</kbd> to send
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
