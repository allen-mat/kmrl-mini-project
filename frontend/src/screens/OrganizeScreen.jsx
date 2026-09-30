import { useState } from "react";
import { ArrowRight, Eye, Folders, CopySimple } from "@phosphor-icons/react";
import { api } from "../api";
import { Badge, EmptyState, ErrorBox, Mono, PageHeader, Spinner } from "./ui";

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

  const applied = plan?.mode === "apply";

  return (
    <div>
      <PageHeader title="Organize folders">
        Sorts every file in a folder and suggests a clear name, like{" "}
        <Mono>date_department_type_subject</Mono>. Files are copied, never moved
        or deleted.
      </PageHeader>

      <div className="panel p-4">
        <label className="mb-1.5 block text-[13px] font-medium" htmlFor="folder">
          Folder
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            id="folder"
            value={folder}
            onChange={(e) => {
              setFolder(e.target.value);
              setPlan(null); // a new path needs a new preview
            }}
            placeholder="data/demo_corpus"
            className="field font-mono text-[13px]"
          />
          <button onClick={() => run(false)} disabled={busy} className="btn">
            <Eye />
            Preview
          </button>
          <button
            onClick={() => run(true)}
            disabled={busy || !plan || applied}
            title={!plan ? "Preview the plan first" : undefined}
            className="btn btn-primary"
          >
            <CopySimple />
            Copy into place
          </button>
        </div>
        <p className="mt-2 text-[13px] text-ink/60">
          Leave blank to use <Mono>data/archive</Mono>. Preview first; nothing is
          written until you copy.
        </p>
      </div>

      <div className="mt-6">
        {busy && (
          <Spinner label="Reading and sorting each file. This runs the full pipeline per file, so it can take a while." />
        )}
        {error && <ErrorBox message={error} />}
      </div>

      {plan && !busy && (
        <div>
          <div className="mb-2.5 flex flex-wrap items-center gap-2 text-[13px] text-ink/60">
            <Badge tone={applied ? "brand" : "warn"}>{applied ? "Copied" : "Preview only"}</Badge>
            <span>
              {plan.planned} planned, {plan.failed} failed, from <Mono>{plan.folder}</Mono>
            </span>
          </div>

          <div className="panel overflow-hidden">
            {plan.entries.length === 0 && plan.errors.length === 0 ? (
              <EmptyState icon={Folders} title="No files in that folder">
                Check the path and try again.
              </EmptyState>
            ) : (
              <ul className="divide-y divide-line">
                {plan.entries.map((e, i) => (
                  <li key={i} className="px-5 py-3.5">
                    <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                      <span className="min-w-0 truncate font-medium">{e.file}</span>
                      {e.kind === "cad" ? (
                        <Badge tone="plain">CAD, catalogued</Badge>
                      ) : (
                        <span className="flex shrink-0 gap-1.5">
                          <Badge>{e.department}</Badge>
                          <Badge tone="plain">{e.doc_type}</Badge>
                        </span>
                      )}
                    </div>
                    {e.destination && (
                      <div className="mt-1 flex min-w-0 items-center gap-1.5 text-xs text-ink/60">
                        <ArrowRight size={13} className="shrink-0" />
                        <span className="truncate font-mono">{e.destination}</span>
                      </div>
                    )}
                  </li>
                ))}
                {plan.errors.map((e, i) => (
                  <li key={`err-${i}`} className="flex flex-wrap gap-2 bg-danger/5 px-5 py-3.5">
                    <span className="font-medium">{e.file}</span>
                    <span className="text-danger">{e.error}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
