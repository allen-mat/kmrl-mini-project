import { useEffect, useState } from "react";
import {
  DownloadSimple,
  NotePencil,
  Tag,
} from "@phosphor-icons/react";
import { api, BASE } from "../api";
import { Badge, Drawer, Mono, pct } from "./ui";

function LabelEditor({ doc, onSaved, onCancel }) {
  const [taxonomy, setTaxonomy] = useState(null);
  const [dept, setDept] = useState(doc.department || "");
  const [dtype, setDtype] = useState(doc.doc_type || "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.documents(null, null).then(setTaxonomy).catch(() => {});
  }, []);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const updated = await api.updateLabels(doc.doc_id, {
        department: dept,
        docType: dtype,
      });
      onSaved(updated);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mb-6 rounded-xl bg-raised p-4">
      <div className="label">Fix labels</div>
      <p className="mt-0.5 text-[13px] text-ink/60">
        Saved corrections also become training examples for the classifier.
      </p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1 block text-[13px] font-medium">Department</span>
          <select value={dept} onChange={(e) => setDept(e.target.value)} className="field">
            {taxonomy?.departments?.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
        <label className="block">
          <span className="mb-1 block text-[13px] font-medium">Document type</span>
          <select value={dtype} onChange={(e) => setDtype(e.target.value)} className="field">
            {taxonomy?.doc_types?.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
      </div>
      {error && <div className="mt-2 text-sm text-danger">{error}</div>}
      <div className="mt-3 flex gap-2">
        <button onClick={save} disabled={saving} className="btn btn-primary btn-sm">
          {saving ? "Saving…" : "Save labels"}
        </button>
        <button onClick={onCancel} className="btn btn-sm">
          Cancel
        </button>
      </div>
    </div>
  );
}

function Section({ title, children }) {
  return (
    <section>
      <h3 className="label mb-2">{title}</h3>
      {children}
    </section>
  );
}

// The full record for one document, as a slide-over from the right.
// onChanged(updated) lets the list behind refresh after a label fix.
export default function DocumentDetail({ doc: initialDoc, onClose, onChanged }) {
  const [doc, setDoc] = useState(initialDoc);
  const [similar, setSimilar] = useState(null);
  const [editing, setEditing] = useState(false);
  const [refs, setRefs] = useState(null);
  const [noting, setNoting] = useState(null);
  const [notingBusy, setNotingBusy] = useState(false);

  useEffect(() => {
    api
      .similar(doc.doc_id)
      .then((r) => setSimilar(r.similar))
      .catch(() => setSimilar([]));
    api
      .references(doc.doc_id)
      .then(setRefs)
      .catch(() => {});
  }, [doc.doc_id]);

  async function draftNoting() {
    setNotingBusy(true);
    try {
      const r = await api.noting(doc.doc_id);
      setNoting(r.noting);
    } catch (e) {
      setNoting(`Could not draft the noting: ${e.message}`);
    } finally {
      setNotingBusy(false);
    }
  }

  const isCad = doc.kind === "cad";
  const entities = doc.entities || {};
  const hasRefs = refs?.cites?.length > 0 || refs?.cited_by?.length > 0;
  const details = [
    ["reference_numbers", "Reference", true],
    ["amounts", "Amount", true],
    ["addressed_to", "Addressed to"],
    ["dates", "Dates mentioned"],
  ].filter(([key]) => entities[key]?.length > 0);

  const meta = (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5 text-[13px] text-ink/60">
      {isCad ? (
        <Badge tone="plain">CAD drawing, catalogued only</Badge>
      ) : (
        <>
          <Badge>{doc.department}</Badge>
          <Badge tone="plain">{doc.doc_type}</Badge>
          {doc.corrected && <Badge tone="plain">Checked by a person</Badge>}
        </>
      )}
      {doc.date && <span>{doc.date}</span>}
      {!isCad && doc.confidence != null && (
        <span className={doc.confidence < 0.7 ? "font-medium text-accent" : undefined}>
          {pct(doc.confidence)} confident
        </span>
      )}
      <span>{doc.chunks} passages</span>
    </div>
  );

  const footer = (
    <>
      {!isCad && doc.markdown && (
        <button onClick={draftNoting} disabled={notingBusy} className="btn btn-primary">
          <NotePencil />
          {notingBusy ? "Drafting…" : "Draft office noting"}
        </button>
      )}
      {!isCad && (
        <button onClick={() => setEditing((v) => !v)} className="btn">
          <Tag />
          Fix labels
        </button>
      )}
      {doc.markdown && (
        <a href={`${BASE}/documents/${doc.doc_id}/markdown`} download className="btn">
          <DownloadSimple />
          Markdown
        </a>
      )}
    </>
  );

  return (
    <Drawer title={doc.filename} meta={meta} onClose={onClose} footer={footer}>
      {editing && (
        <LabelEditor
          doc={doc}
          onCancel={() => setEditing(false)}
          onSaved={(updated) => {
            setDoc(updated);
            setEditing(false);
            onChanged?.(updated);
          }}
        />
      )}

      <div className="space-y-6">
        {noting && (
          <Section title="Office noting (draft)">
            <div className="rounded-xl border border-line p-4">
              <div className="prose-draft">{noting}</div>
              <button
                onClick={() => navigator.clipboard?.writeText(noting)}
                className="btn btn-sm mt-3"
              >
                Copy text
              </button>
            </div>
          </Section>
        )}

        {doc.summary && (
          <Section title="Summary">
            <p className="leading-relaxed">{doc.summary}</p>
          </Section>
        )}

        {doc.key_points?.length > 0 && (
          <Section title="Key points">
            <ul className="list-disc space-y-1.5 pl-5 leading-relaxed marker:text-ink/40">
              {doc.key_points.map((kp, i) => (
                <li key={i}>{kp}</li>
              ))}
            </ul>
          </Section>
        )}

        {entities.deadlines?.length > 0 && (
          <Section title="Deadlines and actions">
            <ul className="space-y-1.5">
              {entities.deadlines.map((d, i) => (
                <li key={i} className="flex gap-3 rounded-lg bg-accent/10 px-3 py-2.5 text-[13.5px]">
                  <span className="shrink-0 font-medium whitespace-nowrap text-accent">
                    {d.date || "No date"}
                  </span>
                  <span>{d.what}</span>
                </li>
              ))}
            </ul>
          </Section>
        )}

        {details.length > 0 && (
          <Section title="Details found">
            <dl className="grid grid-cols-[8.5rem_minmax(0,1fr)] gap-x-4 gap-y-2 text-[13.5px]">
              {details.map(([key, label, mono]) => (
                <div key={key} className="contents">
                  <dt className="text-ink/60">{label}</dt>
                  <dd className="m-0 space-y-0.5 break-words">
                    {entities[key].map((v, i) => (
                      <div key={i}>{mono ? <Mono>{v}</Mono> : v}</div>
                    ))}
                  </dd>
                </div>
              ))}
            </dl>
          </Section>
        )}

        {hasRefs && (
          <Section title="Cross-references">
            <ul className="space-y-2 text-[13.5px]">
              {refs.cites.map((r) => (
                <li key={"c" + r.doc_id}>
                  <span className="text-ink/60">Cites </span>
                  <span className="font-medium">{r.filename}</span>
                  {r.via?.length > 0 && (
                    <div className="font-mono text-xs text-ink/50">{r.via.join(", ")}</div>
                  )}
                </li>
              ))}
              {refs.cited_by.map((r) => (
                <li key={"b" + r.doc_id}>
                  <span className="text-ink/60">Cited by </span>
                  <span className="font-medium">{r.filename}</span>
                  {r.via?.length > 0 && (
                    <div className="font-mono text-xs text-ink/50">{r.via.join(", ")}</div>
                  )}
                </li>
              ))}
            </ul>
          </Section>
        )}

        {similar?.length > 0 && (
          <Section title="Related documents">
            <ul className="divide-y divide-line rounded-lg border border-line text-[13.5px]">
              {similar.map((s) => (
                <li key={s.doc_id} className="flex items-center justify-between gap-3 px-3 py-2">
                  <span className="min-w-0 truncate" title={s.filename}>
                    {s.filename}
                  </span>
                  <span className="shrink-0 text-xs tabular-nums text-ink/55">
                    {pct(s.score)} similar
                  </span>
                </li>
              ))}
            </ul>
          </Section>
        )}

        {doc.cad_meta && (
          <Section title="Drawing metadata">
            <pre className="overflow-x-auto rounded-lg bg-raised p-4 font-mono text-xs leading-5">
              {JSON.stringify(doc.cad_meta, null, 2)}
            </pre>
          </Section>
        )}

        {doc.markdown && (
          <Section title="Converted text">
            <details>
              <summary className="link cursor-pointer text-[13.5px]">
                Show the text this document was converted to
              </summary>
              <pre className="mt-3 max-h-[28rem] overflow-auto rounded-lg bg-raised p-4 font-mono text-xs leading-relaxed whitespace-pre-wrap">
                {doc.markdown}
              </pre>
            </details>
          </Section>
        )}
      </div>
    </Drawer>
  );
}
