import { useState } from "react";
import { downloadFile } from "../api";

// Tiny shared UI atoms, kept together to avoid a components/ sprawl.

// Every screen opens the same way: a Newsreader title set straight on the
// page ground (no card), a line of context, and optional actions.
export function PageHeader({ title, children, actions }) {
  return (
    <header className="mb-8 flex flex-col gap-5 border-b border-line pb-7 md:flex-row md:items-end md:justify-between">
      <div className="max-w-2xl">
        <h2 className="display display-glow text-[34px] sm:text-[40px]">{title}</h2>
        {children && (
          <p className="mt-3 text-[15px] leading-relaxed text-ink/60">
            {children}
          </p>
        )}
      </div>
      {actions && (
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {actions}
        </div>
      )}
    </header>
  );
}

// A panel. `flush` drops the padding for list/table bodies that run
// edge-to-edge with their own row dividers.
export function SectionCard({
  title,
  children,
  actions,
  description,
  flush = false,
  className = "",
}) {
  const hasHead = title || actions || description;
  return (
    <section className={`panel ${flush ? "overflow-hidden" : "p-5 sm:p-6"} ${className}`}>
      {hasHead && (
        <div
          className={`flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between ${
            flush ? "border-b border-line px-5 py-4 sm:px-6" : "mb-5"
          }`}
        >
          <div className="min-w-0">
            {title && (
              <h3 className="text-[15px] font-semibold text-ink">{title}</h3>
            )}
            {description && (
              <p className="mt-1 max-w-2xl text-sm leading-6 text-ink/55">
                {description}
              </p>
            )}
          </div>
          {actions && (
            <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>
          )}
        </div>
      )}
      {children}
    </section>
  );
}

// A row of figures inside one panel, divided by hairlines — not a grid of
// identical cards. tone="accent" puts the figure in brass (needs attention).
export function StatStrip({ items, className = "" }) {
  return (
    <div
      className={`panel grid grid-cols-2 divide-line sm:flex sm:divide-x ${className}`}
    >
      {items.map((it, i) => (
        <div
          key={i}
          className={`min-w-0 flex-1 px-5 py-4 ${
            i % 2 === 1 ? "border-l border-line sm:border-l-0" : ""
          } ${i >= 2 ? "border-t border-line sm:border-t-0" : ""}`}
        >
          <div
            className={`text-[26px] font-medium leading-none tracking-tight tabular-nums ${
              it.tone === "accent" ? "text-accent" : "text-ink"
            }`}
          >
            {it.value}
          </div>
          <div className="mt-2 text-[13px] text-ink/55">{it.label}</div>
          {it.meta && <div className="mt-0.5 text-xs text-ink/38">{it.meta}</div>}
        </div>
      ))}
    </div>
  );
}

// teal = department (jade), amber = doc type / attention (brass), plain = meta.
export function Badge({ children, tone = "teal" }) {
  const tones = {
    teal: "bg-brand/10 text-brand",
    amber: "bg-accent/10 text-accent",
    plain: "bg-ink/6 text-ink/65",
  };
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium ${tones[tone]}`}
    >
      {children}
    </span>
  );
}

// A 0–1 score as a number over a short bar.
export function Meter({ value, tone = "brand" }) {
  const pct = Math.round((value || 0) * 100);
  return (
    <div className="w-16 text-right">
      <div className="text-lg font-medium tabular-nums text-ink">{pct}%</div>
      <div className="mt-1.5 h-[3px] rounded-full bg-ink/8">
        <div
          className={`h-full rounded-full ${tone === "accent" ? "bg-accent" : "bg-brand"}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

// Literal strings — paths, reference numbers, model names — read in mono.
export function Mono({ children, className = "" }) {
  return (
    <span className={`font-mono text-[0.92em] ${className}`}>{children}</span>
  );
}

export function ErrorBox({ message }) {
  return (
    <div
      role="alert"
      className="mb-5 flex gap-3 rounded-xl border border-danger/25 bg-danger/8 px-4 py-3 text-sm text-danger"
    >
      <span aria-hidden="true" className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-danger" />
      <span>{message}</span>
    </div>
  );
}

export function Spinner({ label }) {
  return (
    <div className="my-5 flex items-center gap-3 text-sm text-ink/55">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-brand/25 border-t-brand" />
      {label}
    </div>
  );
}

// Inline Markdown: **bold**, *italic*, `code`, and [n] citation markers.
function inline(text, keyBase) {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\[\d+\])/g);
  return parts.map((p, i) => {
    const key = `${keyBase}-${i}`;
    if (/^\*\*[^*]+\*\*$/.test(p)) return <strong key={key} className="font-semibold text-ink">{p.slice(2, -2)}</strong>;
    if (/^\*[^*]+\*$/.test(p)) return <em key={key}>{p.slice(1, -1)}</em>;
    if (/^`[^`]+`$/.test(p)) return <code key={key} className="font-mono text-[0.9em]">{p.slice(1, -1)}</code>;
    const cite = p.match(/^\[(\d+)\]$/);
    if (cite)
      return (
        <sup
          key={key}
          className="mx-0.5 inline-flex h-4 min-w-4 items-center justify-center rounded bg-brand/15 px-1 text-[10px] font-semibold text-brand"
        >
          {cite[1]}
        </sup>
      );
    return p;
  });
}

// The model writes Markdown (drafts, answers). Render the small subset it
// uses — headings, bullet and numbered lists, paragraphs, inline emphasis —
// as elements, so staff see a formatted draft instead of ** and ## marks.
export function Markdown({ text, className = "" }) {
  const blocks = [];
  let list = null;
  const flush = () => {
    if (list) blocks.push(list);
    list = null;
  };
  (text || "").split("\n").forEach((raw) => {
    const line = raw.trimEnd();
    const h = line.match(/^\s*(#{1,4})\s+(.*)$/);
    const ul = line.match(/^\s*[-*•]\s+(.*)$/);
    const ol = line.match(/^\s*(\d+)[.)]\s+(.*)$/);
    if (h) {
      flush();
      blocks.push({ type: "h", level: h[1].length, text: h[2].replace(/\*\*/g, "") });
    } else if (ul || ol) {
      const type = ul ? "ul" : "ol";
      if (!list || list.type !== type) {
        flush();
        list = { type, items: [], start: ol ? Number(ol[1]) : 1 };
      }
      list.items.push(ul ? ul[1] : ol[2]);
    } else if (!line.trim()) {
      flush();
    } else if (list && /^\s{2,}/.test(raw)) {
      list.items[list.items.length - 1] += " " + line.trim();
    } else {
      flush();
      const last = blocks[blocks.length - 1];
      if (last && last.type === "p" && !last.closed) last.text += "\n" + line;
      else blocks.push({ type: "p", text: line });
    }
    if (!line.trim() && blocks.length) blocks[blocks.length - 1].closed = true;
  });
  flush();
  return (
    <div className={`space-y-3 ${className}`}>
      {blocks.map((b, i) => {
        if (b.type === "h")
          return (
            <p key={i} className={`font-semibold text-ink ${b.level <= 2 ? "pt-1" : ""}`}>
              {inline(b.text, i)}
            </p>
          );
        if (b.type === "ul" || b.type === "ol") {
          const Tag = b.type;
          return (
            <Tag
              key={i}
              start={b.type === "ol" ? b.start : undefined}
              className={`space-y-1 pl-5 ${b.type === "ul" ? "list-disc" : "list-decimal"}`}
            >
              {b.items.map((it, j) => (
                <li key={j}>{inline(it, `${i}-${j}`)}</li>
              ))}
            </Tag>
          );
        }
        return (
          <p key={i} className="whitespace-pre-wrap">
            {inline(b.text, i)}
          </p>
        );
      })}
    </div>
  );
}

// A download that sends the sign-in token. A plain <a href download> can't
// (the browser adds no Authorization header), so with login on every such
// link saved a 401 error instead of the file.
export function DownloadButton({ path, filename, title, children }) {
  const [state, setState] = useState("idle");
  return (
    <button
      type="button"
      title={state === "error" ? "Download failed, try again" : title}
      disabled={state === "busy"}
      onClick={async () => {
        setState("busy");
        try {
          await downloadFile(path, filename);
          setState("idle");
        } catch {
          setState("error");
        }
      }}
      className="btn btn-quiet btn-sm"
    >
      {state === "busy" ? "Preparing…" : state === "error" ? "Download failed, retry" : children}
    </button>
  );
}

// A document's name, linking to its record (#documents/<id>). Every place a
// file is named — search results, Ask sources, deadlines, related documents —
// opens it, and the browser's back button returns.
export function DocLink({ id, children, className = "" }) {
  if (!id) return <span className={className}>{children}</span>;
  return (
    <a
      href={`#documents/${encodeURIComponent(id)}`}
      className={`underline-offset-2 hover:text-brand hover:underline focus-visible:text-brand focus-visible:underline focus-visible:outline-none ${className}`}
    >
      {children}
    </a>
  );
}
