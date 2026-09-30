import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Mono, PageHeader, SectionCard, SkeletonRows } from "./ui";

function Row({ label, children }) {
  return (
    <div className="flex items-center justify-between gap-4 px-5 py-3">
      <dt className="text-ink/60">{label}</dt>
      <dd className="m-0 min-w-0 truncate text-right">{children}</dd>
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
    <SectionCard
      flush
      className="mt-4"
      title="Audit trail"
      description="Every sign-in, upload and label change. Only admins can see this."
    >
      {entries.length === 0 && (
        <div className="px-5 py-8 text-sm text-ink/55">No activity recorded yet.</div>
      )}
      {entries.length > 0 && (
        <div className="max-h-96 overflow-auto">
          <table className="w-full min-w-[640px] table-fixed border-collapse text-left text-[13px]">
            <colgroup>
              <col className="w-[10.5rem]" />
              <col className="w-[8rem]" />
              <col className="w-[10rem]" />
              <col />
            </colgroup>
            <thead className="sticky top-0 bg-surface">
              <tr className="border-b border-line text-ink/60">
                <th className="px-5 py-2 font-medium">When</th>
                <th className="px-3 py-2 font-medium">User</th>
                <th className="px-3 py-2 font-medium">Action</th>
                <th className="px-5 py-2 font-medium">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {entries.map((e, i) => (
                <tr key={i}>
                  <td className="px-5 py-2 whitespace-nowrap text-ink/60 tabular-nums">
                    {e.ts.slice(0, 16).replace("T", " ")}
                  </td>
                  <td className="truncate px-3 py-2 font-medium">{e.username}</td>
                  <td className="truncate px-3 py-2">{e.action}</td>
                  <td className="truncate px-5 py-2 text-ink/65" title={e.detail}>
                    {e.detail}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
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
        What this installation is running. Unless a remote model server is set
        below, no document, question or search leaves this machine.
      </PageHeader>

      {error && <ErrorBox message={error} />}
      {!info && !error && <SkeletonRows rows={4} />}

      {info && (
        <div className="grid gap-4 md:grid-cols-2">
          <SectionCard flush title="Language model">
            <dl className="m-0 divide-y divide-line">
              <Row label="Status">
                {info.llm_reachable ? <Badge>Ready</Badge> : <Badge tone="bad">Not running</Badge>}
              </Row>
              <Row label="Runs on">
                {info.llm_backend === "mlx"
                  ? "MLX, in-process"
                  : info.llm_backend === "openai"
                    ? "OpenAI-compatible server"
                    : "Ollama, local server"}
              </Row>
              <Row label="Model">
                <Mono>{info.llm_model}</Mono>
              </Row>
              <Row label="Fine-tuned adapter">
                {info.adapter ? <Mono>{info.adapter}</Mono> : "None, base model"}
              </Row>
              <Row label="Embeddings">
                <Mono>{info.embed_model}</Mono>
              </Row>
            </dl>
          </SectionCard>

          <SectionCard flush title="Search index">
            <dl className="m-0 divide-y divide-line">
              <Row label="Documents">{info.documents?.total ?? 0}</Row>
              <Row label="Passages indexed">{info.chunks_indexed ?? "-"}</Row>
              <Row label="Departments">{info.taxonomy.departments.length}</Row>
              <Row label="Document types">{info.taxonomy.doc_types.length}</Row>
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
            <div className="mb-1.5 text-[13px] text-ink/60">Departments</div>
            <div className="mb-4 flex flex-wrap gap-1.5">
              {info.taxonomy.departments.map((d) => (
                <Badge key={d}>{d}</Badge>
              ))}
            </div>
            <div className="mb-1.5 text-[13px] text-ink/60">Document types</div>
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
