import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Mono, PageHeader, Spinner } from "./ui";

export default function OrganizeScreen() {
  const [folder, setFolder] = useState("");
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [suggested, setSuggested] = useState([]);

  // Offer folders that actually contain documents, and start with the
  // first, so Preview never runs on an empty default folder.
  useEffect(() => {
    api
      .organizeFolders()
      .then((r) => {
        setSuggested(r.folders || []);
        if (r.folders?.length) setFolder((f) => f || r.folders[0].path);
      })
      .catch(() => {});
  }, []);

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
      <PageHeader title="Organize a folder">
        Classifies every file in a folder and proposes a consistent name and
        location, in the form <Mono className="text-ink/80">date_department_type_subject</Mono>.
        Originals are copied, never moved or deleted.
      </PageHeader>

      <div className="panel flex flex-col gap-2 p-2 focus-within:border-brand/40 sm:flex-row sm:items-center">
        <input
          value={folder}
          onChange={(e) => setFolder(e.target.value)}
          aria-label="Folder path"
          placeholder="Folder path, e.g. data/demo_corpus"
          className="min-w-0 flex-1 bg-transparent px-4 py-3 font-mono text-sm text-ink outline-none placeholder:font-sans placeholder:text-ink/32"
        />
        <button
          onClick={() => run(false)}
          disabled={busy}
          className="btn btn-quiet"
        >
          Preview
        </button>
        <button
          onClick={() => run(true)}
          disabled={busy || !plan || plan.mode === "apply"}
          title={!plan ? "Preview the plan first" : undefined}
          className="btn btn-primary"
        >
          Copy into place
        </button>
      </div>
      <p className="mt-2 px-1 text-xs text-ink/40">
        Preview first. Nothing is written until you copy.
      </p>
      {suggested.length > 0 && (
        <div className="mt-3 flex flex-wrap items-center gap-2 px-1 text-xs text-ink/45">
          <span>Folders with documents:</span>
          {suggested.map((s) => (
            <button
              key={s.path}
              type="button"
              onClick={() => {
                setFolder(s.path);
                setPlan(null);
              }}
              className={`rounded-md border px-2 py-1 font-mono ${
                folder === s.path ? "border-brand/50 text-brand" : "border-line text-ink/60 hover:text-ink"
              }`}
            >
              {s.path} · {s.files}
            </button>
          ))}
        </div>
      )}

      <div className="mt-8">
        {busy && (
          <Spinner label="Classifying each file in the folder. This runs the full pipeline per file, so it can take a while…" />
        )}
        {error && <ErrorBox message={error} />}
      </div>

      {plan && !busy && (
        <div>
          <div className="mb-4 flex flex-wrap items-center gap-3 text-sm">
            <span
              className={`inline-flex items-center gap-2 font-medium ${
                plan.mode === "apply" ? "text-brand" : "text-accent"
              }`}
            >
              <span className="h-1.5 w-1.5 rounded-full bg-current" />
              {plan.mode === "apply" ? "Copied" : "Preview only"}
            </span>
            <span className="text-ink/50">
              {plan.planned} planned, {plan.failed} failed, from{" "}
              <Mono>{plan.folder}</Mono>
            </span>
          </div>

          <ul className="panel divide-y divide-line overflow-hidden">
            {plan.entries.length === 0 && plan.errors.length === 0 && (
              <li className="px-6 py-10 text-center text-sm text-ink/50">
                That folder has no files to organize. Check the path.
              </li>
            )}
            {plan.entries.map((e, i) => (
              <li key={i} className="px-5 py-4 sm:px-6">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <span className="min-w-0 truncate text-sm text-ink/85">
                    {e.file}
                  </span>
                  {e.kind === "cad" ? (
                    <Badge tone="amber">CAD, catalogued</Badge>
                  ) : (
                    <span className="flex shrink-0 gap-1.5">
                      <Badge>{e.department}</Badge>
                      <Badge tone="plain">{e.doc_type}</Badge>
                    </span>
                  )}
                </div>
                {e.destination && (
                  <div className="mt-1.5 truncate font-mono text-xs text-brand/80">
                    {e.destination}
                  </div>
                )}
              </li>
            ))}
            {plan.errors.map((e, i) => (
              <li key={`err-${i}`} className="bg-danger/5 px-5 py-4 text-sm sm:px-6">
                <span className="text-ink/85">{e.file}</span>
                <span className="ml-2 text-danger">{e.error}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
