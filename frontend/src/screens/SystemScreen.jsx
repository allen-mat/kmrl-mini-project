import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Mono, PageHeader, SectionCard, Spinner } from "./ui";

function Row({ label, children }) {
  return (
    <div className="flex items-center justify-between gap-4 px-5 py-3 text-sm sm:px-6">
      <dt className="text-ink/50">{label}</dt>
      <dd className="min-w-0 truncate text-right text-ink/90">{children}</dd>
    </div>
  );
}

function AuditTrail() {
  const [entries, setEntries] = useState(null);
  useEffect(() => {
    api.audit().then((r) => setEntries(r.entries)).catch(() => setEntries([]));
  }, []);
  if (entries === null) return null;
  return (
    <SectionCard flush className="mt-6" title="Audit trail" description="Every sign-in, upload and label change. Visible to admins only.">
      {entries.length === 0 && (
        <div className="px-6 py-8 text-sm text-ink/40">No activity recorded yet.</div>
      )}
      <ul className="max-h-96 divide-y divide-line overflow-y-auto">
        {entries.map((e, i) => (
          <li
            key={i}
            className="grid gap-1 px-5 py-2.5 text-[13px] sm:grid-cols-[9.5rem_6rem_8rem_1fr] sm:gap-3 sm:px-6"
          >
            <span className="tabular-nums text-ink/40">
              {e.ts.slice(0, 16).replace("T", " ")}
            </span>
            <span className="truncate text-brand">{e.username}</span>
            <span className="truncate text-ink/70">{e.action}</span>
            <span className="min-w-0 truncate text-ink/50">{e.detail}</span>
          </li>
        ))}
      </ul>
    </SectionCard>
  );
}

export default function SystemScreen({ user }) {
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .system()
      .then(setInfo)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div>
      <PageHeader title="System">
        What this deployment is running. Every component below lives on this
        machine; no document, query or embedding leaves it.
      </PageHeader>

      {error && <ErrorBox message={error} />}
      {!info && !error && <Spinner label="Reading system configuration…" />}

      {info?.memory?.tight && (
        <div className="mb-6 rounded-xl border border-accent/25 bg-accent/5 px-5 py-4 text-sm leading-6 text-ink/75">
          <span className="font-medium text-accent">Memory is tight.</span>{" "}
          The machine is {info.memory.swapping ? "reading memory back from disk" : `under ${info.memory.pressure} memory pressure`},
          so model calls will slow down sharply (an answer that normally takes
          10 seconds can take minutes). Docket has already unloaded any other
          models; close other apps, or restart the machine before a demo.
        </div>
      )}

      {info && (
        <div className="grid gap-6 md:grid-cols-2">
          <SectionCard flush title="Inference">
            <dl className="divide-y divide-line">
              <Row label="Backend">
                {info.llm_backend === "mlx"
                  ? "MLX, in-process"
                  : info.llm_backend === "openai"
                    ? "OpenAI-compatible server"
                    : "Ollama, local server"}
              </Row>
              <Row label="Model">
                <Mono>{info.llm_model}</Mono>
              </Row>
              <Row label="Status">
                <span className="inline-flex items-center gap-2">
                  <span
                    className={`h-2 w-2 rounded-full ${
                      info.llm_reachable ? "bg-brand" : "bg-danger"
                    }`}
                  />
                  {info.llm_reachable ? "Ready" : "Not running"}
                </span>
              </Row>
              <Row label="Fine-tuned adapter">
                {info.adapter ? <Mono>{info.adapter}</Mono> : "None, base model"}
              </Row>
              <Row label="Embeddings">
                <Mono>{info.embed_model}</Mono>
              </Row>
              <Row label="Reranker">
                {info.reranker_model ? <Mono>{info.reranker_model}</Mono> : "Off"}
              </Row>
              {info.llm_backend === "ollama" && (
                <Row label="In memory now">
                  {info.loaded_models?.length
                    ? info.loaded_models.map((m) => (
                        <Mono key={m.name}>
                          {m.name} ({(m.size / 1e9).toFixed(1)} GB)
                        </Mono>
                      ))
                    : "Nothing loaded (first request will load it)"}
                </Row>
              )}
            </dl>
          </SectionCard>

          <SectionCard flush title="Local index">
            <dl className="divide-y divide-line">
              <Row label="Documents">{info.documents?.total ?? 0}</Row>
              <Row label="Passages indexed">{info.chunks_indexed ?? "–"}</Row>
              <Row label="Departments">{info.taxonomy.departments.length}</Row>
              <Row label="Document types">{info.taxonomy.doc_types.length}</Row>
              <Row label="OCR languages">
                <Mono>{info.ocr_languages}</Mono>
              </Row>
              {info.memory && (
                <>
                  <Row label="Memory">
                    <span className={info.memory.tight ? "text-accent" : ""}>
                      {info.memory.tight
                        ? info.memory.swapping
                          ? "Swapping now"
                          : `Pressure ${info.memory.pressure}`
                        : "Normal"}
                      {info.memory.ram_available_mb != null &&
                        ` · ${(info.memory.ram_available_mb / 1024).toFixed(1)} GB free`}
                    </span>
                  </Row>
                  {info.memory.backend_mb != null && (
                    <Row label="This backend uses">
                      {(info.memory.backend_mb / 1024).toFixed(1)} GB
                    </Row>
                  )}
                </>
              )}
              {info.calendar_google != null && (
                <Row label="Google Calendar button">
                  {info.calendar_google
                    ? "On: sends a deadline's title when clicked"
                    : "Off"}
                </Row>
              )}
              <Row label="Where it runs">
                {info.local_only === false ? (
                  <span className="text-accent">Uses a remote model server</span>
                ) : (
                  "Entirely on this machine"
                )}
              </Row>
            </dl>
          </SectionCard>

          <SectionCard className="md:col-span-2" title="What the classifier can assign">
            <div className="label mb-2">Departments</div>
            <div className="mb-5 flex flex-wrap gap-1.5">
              {info.taxonomy.departments.map((d) => (
                <Badge key={d}>{d}</Badge>
              ))}
            </div>
            <div className="label mb-2">Document types</div>
            <div className="flex flex-wrap gap-1.5">
              {info.taxonomy.doc_types.map((t) => (
                <Badge key={t} tone="plain">
                  {t}
                </Badge>
              ))}
            </div>
          </SectionCard>
        </div>
      )}
      {user?.role === "admin" && <AuditTrail />}
    </div>
  );
}
