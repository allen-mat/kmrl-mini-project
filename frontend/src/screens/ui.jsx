// Tiny shared UI atoms, kept together to avoid a components/ sprawl.

// Every screen opens the same way: a signage-style title, short context, and
// optional actions. The wrapper doubles as a subtle "control room" card so
// pages feel consistent even when their internals differ.
export function PageHeader({
  title,
  children,
  actions,
  eyebrow = "KMRL archive",
}) {
  return (
    <div className="surface-panel mb-6 rounded-[2rem] px-6 py-6 sm:px-7">
      <div className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
        <div className="max-w-3xl">
          <div className="mb-3 inline-flex rounded-full bg-brand/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.22em] text-brand">
            {eyebrow}
          </div>
          <h2 className="font-display text-[28px] font-bold leading-tight sm:text-[32px]">
            {title}
          </h2>
          {children && (
            <p className="mt-2 max-w-2xl text-sm leading-6 text-ink/62">
              {children}
            </p>
          )}
        </div>
        {actions && (
          <div className="flex flex-wrap items-center gap-2 xl:justify-end">
            {actions}
          </div>
        )}
      </div>
    </div>
  );
}

export function SectionCard({
  title,
  children,
  actions,
  eyebrow,
  description,
  className = "",
}) {
  return (
    <section className={`surface-panel rounded-[1.75rem] p-5 sm:p-6 ${className}`}>
      {(title || actions || eyebrow || description) && (
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            {eyebrow && (
              <div className="mb-2 text-[11px] font-semibold uppercase tracking-[0.22em] text-ink/42">
                {eyebrow}
              </div>
            )}
            {title && (
              <h3 className="font-display text-xl font-bold leading-tight">
                {title}
              </h3>
            )}
            {description && (
              <p className="mt-1 max-w-2xl text-sm leading-6 text-ink/58">
                {description}
              </p>
            )}
          </div>
          {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function StatCard({
  value,
  label,
  meta,
  tone = "teal",
  className = "",
}) {
  const tones = {
    teal: "border-brand/10 bg-brand/6",
    amber: "border-accent/25 bg-accent/10",
    plain: "border-ink/10 bg-white/40 dark:bg-white/3",
  };
  return (
    <div
      className={`rounded-[1.5rem] border p-4 shadow-[0_1px_0_rgba(255,255,255,0.35)_inset] ${tones[tone]} ${className}`}
    >
      <Mono className="text-2xl font-semibold text-brand">{value}</Mono>
      <div className="mt-1 text-xs font-medium uppercase tracking-[0.16em] text-ink/45">
        {label}
      </div>
      {meta && <div className="mt-1 text-xs text-ink/45">{meta}</div>}
    </div>
  );
}

export function Badge({ children, tone = "teal" }) {
  const tones = {
    teal: "border-brand/12 bg-brand/10 text-brand",
    amber: "border-accent/25 bg-accent/14 text-amber-800 dark:text-amber-300",
    plain: "border-ink/10 bg-ink/5 text-ink/62",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-1 text-[11px] font-semibold ${tones[tone]}`}
    >
      {children}
    </span>
  );
}

// Registry data — ref numbers, dates, scores — reads in mono.
export function Mono({ children, className = "" }) {
  return (
    <span className={`font-mono tabular-nums ${className}`}>{children}</span>
  );
}

export function ErrorBox({ message }) {
  return (
    <div className="surface-panel mb-4 rounded-[1.5rem] border border-red-200/80 bg-red-50/90 px-4 py-3 text-sm text-red-700 dark:border-red-900">
      {message}
    </div>
  );
}

export function Spinner({ label }) {
  return (
    <div className="surface-panel flex items-center gap-3 rounded-[1.5rem] px-4 py-4 text-sm text-ink/58">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      {label}
    </div>
  );
}
