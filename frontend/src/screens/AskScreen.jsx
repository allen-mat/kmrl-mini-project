import { useEffect, useRef, useState } from "react";
import { api, askStream } from "../api";
import { Badge, ErrorBox, Markdown, PageHeader, DocLink } from "./ui";
import { VoiceButton } from "./voice";

// The answer as Markdown, with the [n] citations as jade markers.
function AnswerText({ text }) {
  return <Markdown text={text} className="text-[15px] leading-7 text-ink/85" />;
}

function Sources({ sources }) {
  const [open, setOpen] = useState(false);
  if (!sources?.length) return null;
  return (
    <div className="mt-4">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="text-[13px] text-ink/50 hover:text-brand"
      >
        {open ? "Hide" : "Show"} {sources.length} source
        {sources.length > 1 ? "s" : ""}
      </button>
      {open && (
        <ol className="mt-3 divide-y divide-line rounded-xl border border-line">
          {sources.map((s) => (
            <li key={s.n} className="flex gap-3 px-4 py-3 text-sm">
              <span className="mt-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded bg-brand/15 px-1 text-[11px] font-semibold text-brand">
                {s.n}
              </span>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <DocLink id={s.doc_id} className="font-medium text-ink">
                    {s.filename}
                  </DocLink>
                  {s.department && <Badge>{s.department}</Badge>}
                  {s.doc_type && <Badge tone="plain">{s.doc_type}</Badge>}
                </div>
                <div className="mt-1 text-[13px] leading-5 text-ink/45">
                  {s.snippet}…
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

// Same limit as the server (AskRequest.question). Spoken questions can run
// long — two minutes of speech is well over 1,000 characters.
const MAX_QUESTION = 2000;

const EXAMPLES = [
  "What safety issues were reported around platform doors?",
  "Are there any invoices due, and when?",
  "Summarize recent maintenance findings",
];

// The open conversation per user, kept while the page is open, so leaving
// Ask (to open a cited document, say) and coming back resumes the thread.
const lastConversation = new Map();

export default function AskScreen({ user }) {
  const [convs, setConvs] = useState([]);
  const [convId, setConvId] = useState(null);
  const [messages, setMessages] = useState([]); // {role, content, sources}
  const [question, setQuestion] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState(null);
  const bottomRef = useRef(null);
  const abortRef = useRef(null);
  const inputRef = useRef(null);

  const refreshConvs = () =>
    api
      .conversations()
      .then((r) => setConvs(r.conversations))
      .catch(() => {});

  useEffect(() => {
    refreshConvs();
    const resume = lastConversation.get(user?.username);
    if (resume) openConversation(resume);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (convId) lastConversation.set(user?.username, convId);
    else lastConversation.delete(user?.username);
  }, [convId, user?.username]);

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
    if (q.length < 3 || q.length > MAX_QUESTION) {
      setError(
        q.length < 3
          ? "Type a question of at least 3 characters."
          : `Questions can be up to ${MAX_QUESTION} characters; this one is ${q.length}.`,
      );
      return;
    }
    let failed = false;
    let streamError = null;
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

    const controller = new AbortController();
    abortRef.current = controller;
    try {
      await askStream(
        { question: q, conversation_id: convId },
        {
          signal: controller.signal,
          onSources: (msg) => {
            setConvId(msg.conversation_id);
            patchLast((last) => ({ ...last, sources: msg.sources }));
          },
          onToken: (text) =>
            patchLast((last) => ({ ...last, content: last.content + text })),
          onError: (e) => {
            streamError = e;
            setError(e.message);
          },
        },
      );
    } catch (e) {
      if (e.name === "AbortError") {
        // stopped by the person: keep what was written so far
        patchLast((last) => ({
          ...last,
          content:
            (last.content || "").trimEnd() +
            (last.content ? "\n\n" : "") +
            "*Stopped.*",
        }));
      } else {
        failed = true;
        setError(e.message);
        setMessages((m) => m.slice(0, -1)); // drop the empty assistant bubble
      }
    } finally {
      abortRef.current = null;
      if (!failed) {
        patchLast((last) => ({ ...last, pending: false }));
        // the server reported an error before writing anything: don't
        // leave a bubble that says "Reading the relevant records…" forever
        if (streamError)
          setMessages((m) =>
            m[m.length - 1]?.content ? m : m.slice(0, -1),
          );
      }
      setStreaming(false);
      refreshConvs();
    }
  }

  return (
    <div>
      <PageHeader title="Ask the archive">
        Ask a question and follow up on it. Answers are drawn only from indexed
        documents, and each claim cites the record it came from.
      </PageHeader>

      {error && <ErrorBox message={error} />}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[13rem_minmax(0,1fr)]">
        {/* on phones the chat comes first and the history sits below it */}
        <aside className="order-2 self-start lg:sticky lg:top-12 lg:order-none">
          <button onClick={newChat} className="btn btn-quiet btn-sm w-full">
            New conversation
          </button>
          <div className="label mt-6 mb-2 px-2">History</div>
          <div className="max-h-56 space-y-0.5 overflow-y-auto lg:max-h-[30rem]">
            {convs.length === 0 && (
              <p className="px-2 text-sm text-ink/40">
                Past conversations appear here.
              </p>
            )}
            {convs.map((c) => (
              <div
                key={c.id}
                className={`group flex items-center rounded-lg transition-colors ${
                  c.id === convId ? "bg-raised" : "hover:bg-raised/60"
                }`}
              >
                <button
                  onClick={() => openConversation(c.id)}
                  title={c.title}
                  className={`min-w-0 flex-1 truncate px-2 py-2 text-left text-sm ${
                    c.id === convId ? "text-ink" : "text-ink/60"
                  }`}
                >
                  {c.title}
                </button>
                <button
                  type="button"
                  onClick={() => removeConversation(c.id)}
                  aria-label={`Delete conversation ${c.title}`}
                  className="mr-1 rounded px-1.5 py-1 text-ink/30 hover:text-danger focus:opacity-100 lg:opacity-0 lg:group-hover:opacity-100"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </aside>

        <div className="order-1 flex min-h-[28rem] flex-col lg:order-none lg:min-h-[32rem]">
          <div className="flex-1">
            {messages.length === 0 && (
              <div className="py-6">
                <p className="display text-[22px] text-ink/85">
                  What would you like to know?
                </p>
                <div className="mt-6 space-y-2">
                  {EXAMPLES.map((ex) => (
                    <button
                      key={ex}
                      type="button"
                      onClick={() => send(ex)}
                      className="block w-full rounded-xl border border-line px-4 py-3 text-left text-sm text-ink/65 transition-colors hover:border-line-strong hover:bg-raised hover:text-ink"
                    >
                      {ex}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="space-y-8">
              {messages.map((m, i) =>
                m.role === "user" ? (
                  <div key={i} className="flex justify-end">
                    <div className="max-w-[80%] rounded-2xl rounded-br-md bg-raised px-4 py-3 text-[15px] leading-6 text-ink">
                      {m.content}
                    </div>
                  </div>
                ) : (
                  <div key={i} className="flex gap-4">
                    <span
                      aria-hidden="true"
                      className="mt-2 h-2.5 w-2.5 shrink-0 rounded-full border-2 border-brand"
                    />
                    <div className="min-w-0 flex-1">
                      {m.content ? (
                        <AnswerText text={m.content} />
                      ) : (
                        <span className="text-sm text-ink/45">
                          Reading the relevant records…
                        </span>
                      )}
                      {m.pending && m.content && (
                        <span className="ml-1 inline-block h-4 w-[3px] animate-pulse bg-brand align-text-bottom" />
                      )}
                      <Sources sources={m.sources} />
                    </div>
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
            className="panel sticky bottom-4 mt-8 p-2 focus-within:border-brand/40"
          >
            <textarea
              ref={inputRef}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                // Enter sends; ⌘/Ctrl+Enter (or Shift+Enter) adds a line.
                // isComposing: Enter that confirms an IME word must not send.
                if (e.key !== "Enter" || e.nativeEvent.isComposing) return;
                if (e.metaKey || e.ctrlKey) {
                  e.preventDefault();
                  const el = e.currentTarget;
                  el.setRangeText(
                    "\n",
                    el.selectionStart,
                    el.selectionEnd,
                    "end",
                  );
                  setQuestion(el.value);
                } else if (!e.shiftKey && !e.altKey) {
                  e.preventDefault();
                  if (!streaming) send();
                }
              }}
              rows={2}
              maxLength={MAX_QUESTION}
              aria-label="Question"
              placeholder={
                messages.length
                  ? "Ask a follow-up"
                  : "What did the last safety audit flag?"
              }
              className="block w-full resize-none bg-transparent px-3 py-2 text-[15px] leading-6 text-ink outline-none placeholder:text-ink/32"
            />
            <div className="flex items-center justify-between gap-3 px-3 pb-1">
              <span className="text-xs text-ink/35">
                Enter to send · ⌘/Ctrl + Enter for a new line
              </span>
              <div className="flex items-center gap-2">
                <VoiceButton
                  disabled={streaming}
                  onError={setError}
                  onText={(text) => {
                    setError(null);
                    setQuestion((q) =>
                      q.trim() ? `${q.trimEnd()} ${text}` : text,
                    );
                    inputRef.current?.focus();
                  }}
                />
                {streaming ? (
                  <button
                    type="button"
                    onClick={() => abortRef.current?.abort()}
                    className="btn btn-quiet btn-sm"
                  >
                    Stop
                  </button>
                ) : (
                  <button
                    type="submit"
                    disabled={!question.trim()}
                    className="btn btn-primary btn-sm"
                  >
                    Ask
                  </button>
                )}
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
