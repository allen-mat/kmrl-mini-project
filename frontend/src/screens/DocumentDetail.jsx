import { useEffect, useState } from "react";
import { api } from "../api";
import { AddToCalendar } from "./calendar";
import { Badge, Mono, Markdown, DownloadButton, DocLink } from "./ui";

function LabelEditor({ doc, onSaved }) {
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
    <div className="mb-6 rounded-xl border border-line bg-raised/50 p-4">
      <div className="text-sm text-ink/70">
        Correct the labels. Saved corrections also become training examples.
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <select
          value={dept}
          onChange={(e) => setDept(e.target.value)}
          aria-label="Department"
          className="field w-auto py-2"
        >
          {taxonomy?.departments?.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <select
          value={dtype}
          onChange={(e) => setDtype(e.target.value)}
          aria-label="Document type"
          className="field w-auto py-2"
        >
          {taxonomy?.doc_types?.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <button
          onClick={save}
          disabled={saving}
          className="btn btn-primary btn-sm"
        >
          {saving ? "Saving…" : "Save labels"}
        </button>
      </div>
      {error && <div className="mt-2 text-sm text-danger">{error}</div>}
    </div>
  );
}

function Section({ title, children }) {
  return (
    <section className="border-t border-line pt-5">
      <h3 className="label mb-3">{title}</h3>
      {children}
    </section>
  );
}

export default function DocumentDetail({ doc: initialDoc, onBack, canEdit = true, onRemoved }) {
  const [doc, setDoc] = useState(initialDoc);
  const [similar, setSimilar] = useState(null);
  const [editing, setEditing] = useState(false);
  const [refs, setRefs] = useState(null);
  const [noting, setNoting] = useState(null);
  const [notingBusy, setNotingBusy] = useState(false);
  const [confirmRemove, setConfirmRemove] = useState(false);
  const [reread, setReread] = useState(null); // null | "busy" | message
  const [removeError, setRemoveError] = useState(null);

  // Read the document again from its original (after an OCR or model
  // improvement), then show the refreshed record once it's ready.
  async function rereadDocument() {
    setReread("busy");
    const before = doc.processed_at;
    try {
      await api.reprocessDocument(doc.doc_id);
      let labelled = null; // polls since the new labels arrived
      for (let k = 0; k < 600; k++) {
        await new Promise((r) => setTimeout(r, 2000));
        const fresh = await api.document(doc.doc_id);
        if (fresh.status === "error") throw new Error(fresh.error || "re-read failed");
        // wait for the NEW record (the old one stays readable meanwhile)
        if (fresh.processed_at === before || fresh.status !== "ready" || !fresh.department) continue;
        if (fresh.summary) {
          setDoc(fresh);
          setReread("Re-read finished: text, labels and summary are up to date.");
          return;
        }
        // a summary that fails leaves the record without one (and a busy
        // queue delays it): after two minutes show what is there instead
        // of spinning for twenty
        labelled = (labelled ?? -1) + 1;
        if (labelled >= 60) {
          setDoc(fresh);
          setReread("Re-read finished: text and labels are up to date. The summary is not ready yet; the Activity screen shows whether it is queued or failed.");
          return;
        }
      }
      setReread("Still working in the background; check back shortly.");
    } catch (e) {
      setReread(e.message);
    }
  }

  async function remove() {
    setRemoveError(null);
    try {
      await api.removeDocument(doc.doc_id);
      onRemoved?.(doc);
    } catch (e) {
      setRemoveError(e.message);
    }
  }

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
      setNoting(`Could not draft noting: ${e.message}`);
    } finally {
      setNotingBusy(false);
    }
  }

  const entities = doc.entities || {};
  const hasEntities = Object.values(entities).some((v) => v?.length > 0);
  const hasRefs = refs?.cites?.length > 0 || refs?.cited_by?.length > 0;

  return (
    <div>
      <button onClick={onBack} className="link mb-6 text-sm">
        ← Back
      </button>

      <header className="mb-8 border-b border-line pb-7">
        <h2 className="display text-[34px] break-words text-ink sm:text-[40px]">
          {doc.filename}
        </h2>
        <div className="mt-4 flex flex-wrap items-center gap-1.5">
          {doc.kind === "cad" ? (
            <Badge tone="amber">CAD drawing, catalogued and never converted</Badge>
          ) : (
            <>
              <Badge>{doc.department}</Badge>
              <Badge tone="plain">{doc.doc_type}</Badge>
              {doc.corrected && <Badge tone="plain">Checked by a person</Badge>}
            </>
          )}
          <span className="ml-2 flex flex-wrap gap-x-4 text-[13px] text-ink/45">
            {doc.date && <span>{doc.date}</span>}
            {doc.kind !== "cad" && doc.confidence != null && (
              <span
                className={doc.confidence < 0.7 ? "text-accent" : undefined}
              >
                {(doc.confidence * 100).toFixed(0)}% confident
              </span>
            )}
            <span>
              {doc.chunks} passage{doc.chunks === 1 ? "" : "s"} indexed
            </span>
          </span>
        </div>
        <div className="mt-5 flex flex-wrap gap-2">
          {canEdit && doc.kind !== "cad" && (
            <button
              onClick={() => setEditing((v) => !v)}
              className="btn btn-quiet btn-sm"
            >
              {editing ? "Cancel" : "Fix labels"}
            </button>
          )}
          {canEdit && doc.kind !== "cad" && doc.markdown && (
            <button
              onClick={draftNoting}
              disabled={notingBusy}
              className="btn btn-quiet btn-sm"
            >
              {notingBusy ? "Drafting noting…" : "Draft office noting"}
            </button>
          )}
          {doc.markdown && (
            <DownloadButton
              path={`/documents/${doc.doc_id}/markdown`}
              filename={`${(doc.filename || doc.doc_id).replace(/\.[^.]+$/, "")}.md`}
            >
              Download Markdown
            </DownloadButton>
          )}
          {doc.kind !== "cad" && (
            <DownloadButton path={`/documents/${doc.doc_id}/original`} filename={doc.filename}>
              Download original
            </DownloadButton>
          )}
          {canEdit && doc.kind !== "cad" && (
            <button
              type="button"
              onClick={rereadDocument}
              disabled={reread === "busy"}
              className="btn btn-quiet btn-sm"
              title="Read the original again with the current OCR and models"
            >
              {reread === "busy" ? "Re-reading…" : "Re-read document"}
            </button>
          )}
          {canEdit && !doc.hidden && (
            <button
              type="button"
              onClick={() => setConfirmRemove(true)}
              className="btn btn-quiet btn-sm text-ink/60 hover:text-danger"
            >
              Remove from archive
            </button>
          )}
        </div>
        {reread && reread !== "busy" && (
          <p role="status" className="mt-3 text-sm text-ink/60">{reread}</p>
        )}
        {confirmRemove && (
          <div role="alertdialog" aria-label="Confirm removal" className="mt-4 rounded-xl border border-line bg-raised/60 px-4 py-3 text-sm">
            <p className="text-ink/80">
              Remove this document? It stops appearing in search, answers and
              listings. Nothing is deleted: restore it any time from
              Documents → Removed.
            </p>
            <div className="mt-3 flex gap-2">
              <button type="button" onClick={remove} className="btn btn-primary btn-sm">
                Remove
              </button>
              <button type="button" onClick={() => setConfirmRemove(false)} className="btn btn-quiet btn-sm">
                Cancel
              </button>
            </div>
            {removeError && <p className="mt-2 text-xs text-danger">{removeError}</p>}
          </div>
        )}
      </header>

      {editing && (
        <LabelEditor
          doc={doc}
          onSaved={(updated) => {
            setDoc(updated);
            setEditing(false);
          }}
        />
      )}

      <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="min-w-0 space-y-8">
          {doc.summary && (
            <p className="max-w-2xl text-[17px] leading-8 text-ink/85">
              {doc.summary}
            </p>
          )}

          {doc.key_points?.length > 0 && (
            <Section title="Key points">
              <ul className="max-w-2xl space-y-2.5">
                {doc.key_points.map((kp, i) => (
                  <li key={i} className="flex gap-3 text-[15px] leading-6 text-ink/75">
                    <span aria-hidden="true" className="mt-[9px] h-1.5 w-1.5 shrink-0 rounded-full bg-brand/70" />
                    {kp}
                  </li>
                ))}
              </ul>
            </Section>
          )}

          {noting && (
            <Section title="Office noting (draft)">
              <div className="panel px-6 py-5">
                <Markdown text={noting} className="prose-draft" />
              </div>
            </Section>
          )}

          {doc.cad_meta && (
            <Section title="Drawing metadata">
              <pre className="panel overflow-x-auto p-4 font-mono text-xs leading-5 text-ink/70">
                {JSON.stringify(doc.cad_meta, null, 2)}
              </pre>
            </Section>
          )}

          {doc.markdown && (
            <Section title="Converted text">
              <details className="group">
                <summary className="cursor-pointer text-sm text-brand">
                  Show the Markdown this document was converted to
                </summary>
                <pre className="panel mt-3 max-h-[28rem] overflow-auto p-5 font-mono text-xs leading-relaxed whitespace-pre-wrap text-ink/70">
                  {doc.markdown}
                </pre>
              </details>
            </Section>
          )}
        </div>

        <aside className="space-y-8">
          {entities.deadlines?.length > 0 && (
            <Section title="Deadlines and actions">
              <ul className="space-y-3">
                {entities.deadlines.map((d, i) => (
                  <li key={i} className="text-sm">
                    <div className="font-medium text-accent">
                      {d.date || "No date given"}
                    </div>
                    <div className="mt-0.5 text-ink/70">{d.what}</div>
                    {/^\d{4}-\d{2}-\d{2}/.test(d.date || "") && (
                      <div className="mt-1">
                        <AddToCalendar
                          deadline={{
                            doc_id: doc.doc_id,
                            n: i,
                            date: d.date.slice(0, 10),
                            what: d.what,
                            filename: doc.filename,
                            department: doc.department,
                          }}
                        />
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </Section>
          )}

          {hasEntities &&
            [
              ["reference_numbers", "Reference numbers", true],
              ["amounts", "Amounts"],
              ["addressed_to", "Addressed to"],
              ["dates", "Dates mentioned"],
            ].map(
              ([key, label, mono]) =>
                entities[key]?.length > 0 && (
                  <Section key={key} title={label}>
                    <ul className="space-y-1.5 text-sm text-ink/75">
                      {entities[key].map((v, i) => (
                        <li key={i} className="break-words">
                          {mono ? <Mono>{v}</Mono> : v}
                        </li>
                      ))}
                    </ul>
                  </Section>
                ),
            )}

          {hasRefs && (
            <Section title="Cross-references">
              <ul className="space-y-3 text-sm">
                {refs.cites.map((r) => (
                  <li key={"c" + r.doc_id}>
                    <div className="text-xs text-ink/40">Cites</div>
                    <DocLink id={r.doc_id} className="text-ink/80">{r.filename}</DocLink>
                    {r.via?.length > 0 && (
                      <div className="font-mono text-[11px] text-ink/40">
                        {r.via.join(", ")}
                      </div>
                    )}
                  </li>
                ))}
                {refs.cited_by.map((r) => (
                  <li key={"b" + r.doc_id}>
                    <div className="text-xs text-ink/40">Cited by</div>
                    <DocLink id={r.doc_id} className="text-ink/80">{r.filename}</DocLink>
                    {r.via?.length > 0 && (
                      <div className="font-mono text-[11px] text-ink/40">
                        {r.via.join(", ")}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </Section>
          )}

          {similar?.length > 0 && (
            <Section title="Related documents">
              <ul className="space-y-2.5 text-sm">
                {similar.map((s) => (
                  <li key={s.doc_id} className="flex items-baseline justify-between gap-3">
                    <DocLink id={s.doc_id} className="min-w-0 truncate text-ink/80">
                      <span title={s.filename}>{s.filename}</span>
                    </DocLink>
                    <span className="shrink-0 text-xs tabular-nums text-ink/40">
                      {(s.score * 100).toFixed(0)}%
                    </span>
                  </li>
                ))}
              </ul>
            </Section>
          )}
        </aside>
      </div>
    </div>
  );
}
