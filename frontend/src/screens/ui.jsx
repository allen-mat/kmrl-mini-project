// Tiny shared UI atoms, kept together to avoid a components/ sprawl.

export function Badge({ children, tone = "teal" }) {
  const tones = {
    teal: "bg-brand/10 text-brand",
    amber: "bg-accent/15 text-amber-800 dark:text-amber-300",
    plain: "bg-ink/5 text-ink/60",
  };
  return (
    <span
      className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${tones[tone]}`}
    >
      {children}
    </span>
  );
}

export function ErrorBox({ message }) {
  return (
    <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900">
      {message}
    </div>
  );
}

export function Spinner({ label }) {
  return (
    <div className="flex items-center gap-3 py-6 text-sm text-ink/50">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      {label}
    </div>
  );
}
