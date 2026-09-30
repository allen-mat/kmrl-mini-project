// Tiny shared UI atoms, kept together to avoid a components/ sprawl.
import { useEffect, useRef } from "react";
import { WarningCircle, X } from "@phosphor-icons/react";

// Every screen opens the same way: a plain title, one line of context, and
// the screen's actions on the right.
export function PageHeader({ title, children, actions }) {
  return (
    <header className="mb-6 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
      <div className="max-w-2xl">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {children && <p className="mt-1 text-ink/65">{children}</p>}
      </div>
      {actions && (
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {actions}
        </div>
      )}
    </header>
  );
}

// A panel. `flush` drops the padding for lists and tables that run
// edge to edge with their own row dividers.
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
    <section className={`panel ${flush ? "overflow-hidden" : "p-5"} ${className}`}>
      {hasHead && (
        <div
          className={`flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between ${
            flush ? "border-b border-line px-5 py-4" : "mb-4"
          }`}
        >
          <div className="min-w-0">
            {title && <h2 className="label">{title}</h2>}
            {description && (
              <p className="mt-0.5 text-[13px] text-ink/60">{description}</p>
            )}
          </div>
          {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

// A row of figures inside one panel, split by hairlines.
// tone="accent" colours the figure amber (needs attention).
export function StatStrip({ items, className = "" }) {
  return (
    <div className={`panel grid grid-cols-2 sm:flex ${className}`}>
      {items.map((it, i) => (
        <div
          key={i}
          className={`min-w-0 flex-1 px-5 py-4 ${
            i % 2 === 1 ? "border-l border-line" : ""
          } ${i > 0 ? "sm:border-l sm:border-line" : ""} ${
            i >= 2 ? "border-t border-line sm:border-t-0" : ""
          }`}
        >
          <div
            className={`text-2xl font-semibold tracking-tight tabular-nums ${
              it.tone === "accent" ? "text-accent" : ""
            }`}
          >
            {it.value}
          </div>
          <div className="mt-0.5 text-[13px] text-ink/60">{it.label}</div>
          {it.meta && <div className="text-xs text-ink/45">{it.meta}</div>}
        </div>
      ))}
    </div>
  );
}

// brand = department, plain = type or meta, warn = needs attention,
// bad = failed.
export function Badge({ children, tone = "brand" }) {
  const tones = {
    brand: "bg-brand/10 text-brand-dark",
    plain: "bg-raised text-ink/70",
    warn: "bg-accent/12 text-accent",
    bad: "bg-danger/10 text-danger",
  };
  return (
    <span
      className={`inline-flex h-[22px] items-center whitespace-nowrap rounded-md px-2 text-xs font-medium ${
        tones[tone] || tones.brand
      }`}
    >
      {children}
    </span>
  );
}

// Literal strings (paths, reference numbers, model names) read in mono.
export function Mono({ children, className = "" }) {
  return (
    <span className={`font-mono text-[0.92em] tabular-nums ${className}`}>
      {children}
    </span>
  );
}

export function ErrorBox({ message }) {
  return (
    <div
      role="alert"
      className="mb-5 flex items-start gap-2.5 rounded-xl bg-danger/10 px-4 py-3 text-sm text-danger"
    >
      <WarningCircle size={18} className="mt-px shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function Spinner({ label }) {
  return (
    <div className="my-5 flex items-center gap-3 text-sm text-ink/60">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-brand/25 border-t-brand" />
      {label}
    </div>
  );
}

// Grey placeholder rows shaped like the list that is loading.
export function SkeletonRows({ rows = 5 }) {
  return (
    <div className="panel divide-y divide-line" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-4 px-5 py-4">
          <div className="h-4 flex-1 animate-pulse rounded bg-raised" />
          <div className="h-4 w-24 animate-pulse rounded bg-raised" />
          <div className="h-4 w-16 animate-pulse rounded bg-raised" />
        </div>
      ))}
    </div>
  );
}

// A calm "nothing here yet" block that says how to fill it.
export function EmptyState({ icon: Icon, title, children, action }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      {Icon && (
        <span className="mb-3 grid h-11 w-11 place-items-center rounded-xl bg-raised text-ink/55">
          <Icon size={22} />
        </span>
      )}
      <div className="font-medium">{title}</div>
      {children && (
        <p className="mt-1 max-w-sm text-sm text-ink/60">{children}</p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

// Slide-over panel from the right. Escape or the scrim closes it; focus
// moves to the close button on open and back to the opener on close.
export function Drawer({ title, meta, onClose, footer, children }) {
  const closeRef = useRef(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose; // callers pass inline arrows; don't re-run setup
  useEffect(() => {
    const opener = document.activeElement;
    closeRef.current?.focus();
    const onKey = (e) => e.key === "Escape" && onCloseRef.current();
    window.addEventListener("keydown", onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
      opener?.focus?.();
    };
  }, []);

  return (
    <div className="fixed inset-0 z-40">
      <div
        className="scrim-enter absolute inset-0 bg-ink/30 dark:bg-black/50"
        onClick={onClose}
      />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={typeof title === "string" ? title : "Details"}
        className="drawer-enter absolute inset-y-0 right-0 flex w-full max-w-[640px] flex-col bg-surface shadow-[-12px_0_40px_rgba(20,36,32,0.16)]"
      >
        <div className="flex items-start gap-3 border-b border-line px-6 py-5">
          <div className="min-w-0 flex-1">
            <h2 className="break-words text-[17px] font-semibold">{title}</h2>
            {meta && <div className="mt-2">{meta}</div>}
          </div>
          <button
            ref={closeRef}
            onClick={onClose}
            className="btn btn-icon -mr-2"
            aria-label="Close"
          >
            <X size={18} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
        {footer && (
          <div className="flex flex-wrap gap-2 border-t border-line px-6 py-4">
            {footer}
          </div>
        )}
      </aside>
    </div>
  );
}

// "0.8634" -> "86%"
export const pct = (v) => `${Math.round((v || 0) * 100)}%`;
