import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, PageHeader, Spinner } from "./ui";

function Row({ label, children }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-ink/5 px-5 py-3 text-sm last:border-0">
      <span className="text-ink/60">{label}</span>
      <span className="text-right font-medium">{children}</span>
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
    <div className="mt-6 rounded-xl border border-ink/10 bg-surface p-5 shadow-sm">
      <h3 className="mb-3 text-sm font-bold uppercase tracking-wide text-ink/70">
        Audit trail (admin)
      </h3>
      {entries.length === 0 && (
        <div className="text-sm text-ink/40">No activity recorded yet.</div>
      )}
      <div className="max-h-80 space-y-1 overflow-y-auto text-xs">
        {entries.map((e, i) => (
          <div key={i} className="flex items-baseline gap-2">
            <span className="shrink-0 font-mono tabular-nums text-ink/40">
              {e.ts.slice(0, 16).replace("T", " ")}
            </span>
            <span className="shrink-0 font-semibold text-brand">
              {e.username}
            </span>
            <span className="shrink-0 rounded bg-ink/5 px-1.5 py-0.5 font-medium text-ink/60">
              {e.action}
            </span>
            <span className="min-w-0 truncate text-ink/60">{e.detail}</span>
          </div>
        ))}
      </div>
    </div>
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
        What this deployment is running — every component below lives on this
        machine. No document, query, or embedding ever leaves it.
      </PageHeader>

      {error && <ErrorBox message={error} />}
      {!info && !error && <Spinner label="reading system configuration…" />}

      {info && (
        <div className="grid gap-6 md:grid-cols-2">
          <div className="overflow-hidden rounded-xl border border-ink/10 bg-surface shadow-sm">
            <div className="border-b border-ink/10 bg-paper px-5 py-3 text-sm font-bold uppercase tracking-wide text-brand">
              Inference
            </div>
            <Row label="Backend">
              <Badge tone={info.llm_backend === "mlx" ? "amber" : "teal"}>
                {info.llm_backend === "mlx"
                  ? "MLX (in-process)"
                  : "Ollama (local server)"}
              </Badge>
            </Row>
            <Row label="Model">
              <span className="font-mono text-xs">{info.llm_model}</span>
            </Row>
            <Row label="Status">
              {info.llm_reachable ? (
                <Badge>ready</Badge>
              ) : (
                <Badge tone="plain">not running</Badge>
              )}
            </Row>
            <Row label="Fine-tuned adapter">
              {info.adapter ? (
                <Badge tone="amber">{info.adapter}</Badge>
              ) : (
                "none (base model)"
              )}
            </Row>
            <Row label="Embeddings">
              <span className="font-mono text-xs">{info.embed_model}</span>
            </Row>
          </div>

          <div className="overflow-hidden rounded-xl border border-ink/10 bg-surface shadow-sm">
            <div className="border-b border-ink/10 bg-paper px-5 py-3 text-sm font-bold uppercase tracking-wide text-brand">
              Local index
            </div>
            <Row label="Documents">{info.documents?.total ?? 0}</Row>
            <Row label="Chunks indexed">{info.chunks_indexed ?? "—"}</Row>
            <Row label="Departments">
              {info.taxonomy.departments.length} known
            </Row>
            <Row label="Document types">
              {info.taxonomy.doc_types.length} known
            </Row>
            <Row label="Privacy">
              <Badge>100% local</Badge>
            </Row>
          </div>

          <div className="md:col-span-2 overflow-hidden rounded-xl border border-ink/10 bg-surface shadow-sm">
            <div className="border-b border-ink/10 bg-paper px-5 py-3 text-sm font-bold uppercase tracking-wide text-brand">
              Classification taxonomy
            </div>
            <div className="px-5 py-4">
              <div className="mb-1 text-xs font-semibold uppercase text-ink/40">
                Departments
              </div>
              <div className="mb-3 flex flex-wrap gap-1.5">
                {info.taxonomy.departments.map((d) => (
                  <Badge key={d}>{d}</Badge>
                ))}
              </div>
              <div className="mb-1 text-xs font-semibold uppercase text-ink/40">
                Document types
              </div>
              <div className="flex flex-wrap gap-1.5">
                {info.taxonomy.doc_types.map((t) => (
                  <Badge key={t} tone="amber">
                    {t}
                  </Badge>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
      {user?.role === "admin" && <AuditTrail />}
    </div>
  );
}
