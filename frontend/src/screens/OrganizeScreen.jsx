import { useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Spinner } from "./ui";

export default function OrganizeScreen() {
  const [folder, setFolder] = useState("");
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function run(apply) {
    setBusy(true);
    setError(null);
    try {
      const res = apply
        ? await api.organizeApply(folder.trim() || null)
        : await api.organizePlan(folder.trim() || null);
      setPlan(res);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2 className="mb-1 text-2xl font-bold">Auto-organize a folder</h2>
      <p className="mb-5 text-sm text-ink/60">
        Classifies every file and proposes a consistent name and folder:
        <code className="mx-1 rounded bg-ink/5 px-1.5 py-0.5 text-xs">
          date_department_type_subject.ext
        </code>
        Originals are <strong>copied, never moved or deleted</strong>.
      </p>

      <div className="mb-6 flex gap-2">
        <input
          value={folder}
          onChange={(e) => setFolder(e.target.value)}
          placeholder="Folder path (empty = data/archive)"
          className="flex-1 rounded-lg border border-ink/15 bg-surface px-4 py-3 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
        />
        <button
          onClick={() => run(false)}
          disabled={busy}
          className="rounded-lg border-2 border-brand px-5 py-3 text-sm font-semibold text-brand hover:bg-brand/5 disabled:opacity-40"
        >
          Preview (dry run)
        </button>
        <button
          onClick={() => run(true)}
          disabled={busy || !plan || plan.mode === "apply"}
          title={!plan ? "Preview first" : ""}
          className="rounded-lg bg-brand px-5 py-3 text-sm font-semibold text-white hover:bg-brand-dark disabled:opacity-40"
        >
          Apply (copy files)
        </button>
      </div>

      {busy && (
        <Spinner label="classifying every file in the folder — this runs the full pipeline per file…" />
      )}
      {error && <ErrorBox message={error} />}

      {plan && !busy && (
        <div>
          <div className="mb-3 flex items-center gap-3 text-sm">
            <Badge tone={plan.mode === "apply" ? "teal" : "amber"}>
              {plan.mode === "apply" ? "APPLIED" : "DRY RUN"}
            </Badge>
            <span className="text-ink/60">
              {plan.planned} file(s) planned · {plan.failed} failed ·{" "}
              {plan.folder}
            </span>
          </div>

          <div className="overflow-hidden rounded-xl border border-ink/10 bg-surface shadow-sm">
            {plan.entries.map((e, i) => (
              <div
                key={i}
                className="border-b border-ink/5 px-5 py-3 text-sm last:border-0"
              >
                <div className="flex items-center justify-between gap-3">
                  <span className="font-semibold">{e.file}</span>
                  {e.kind === "cad" ? (
                    <Badge tone="amber">catalogued</Badge>
                  ) : (
                    <span className="flex gap-1.5">
                      <Badge>{e.department}</Badge>
                      <Badge tone="amber">{e.doc_type}</Badge>
                    </span>
                  )}
                </div>
                {e.destination && (
                  <div className="mt-1 truncate text-xs text-ink/50">
                    → {e.destination}
                  </div>
                )}
              </div>
            ))}
            {plan.errors.map((e, i) => (
              <div
                key={`err-${i}`}
                className="border-b border-ink/5 bg-red-50 px-5 py-3 text-sm last:border-0"
              >
                <span className="font-semibold">{e.file}</span>
                <span className="ml-2 text-xs text-red-700">{e.error}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
