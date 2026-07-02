import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Spinner } from "./ui";

export default function SearchScreen() {
  const [query, setQuery] = useState("");
  const [dept, setDept] = useState("");
  const [taxonomy, setTaxonomy] = useState(null);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.documents().then(setTaxonomy).catch(() => {});
  }, []);

  async function runSearch(e) {
    e?.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.search(query.trim(), {
        department: dept || undefined,
      });
      setResults(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <h2 className="mb-1 text-2xl font-bold">Semantic search</h2>
      <p className="mb-5 text-sm text-ink/60">
        Ask in natural language — results match by <em>meaning</em>, not
        keywords, including text recovered from scanned PDFs.
      </p>

      <form onSubmit={runSearch} className="mb-6 flex gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder='e.g. "safety circulars about platform doors"'
          className="flex-1 rounded-lg border border-ink/15 bg-white px-4 py-3 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
        />
        <select
          value={dept}
          onChange={(e) => setDept(e.target.value)}
          className="rounded-lg border border-ink/15 bg-white px-3 py-3 text-sm"
        >
          <option value="">All departments</option>
          {taxonomy?.departments?.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="rounded-lg bg-brand px-6 py-3 text-sm font-semibold text-white hover:bg-brand-dark disabled:opacity-40"
        >
          {loading ? "Searching…" : "Search"}
        </button>
      </form>

      {error && <ErrorBox message={error} />}
      {loading && <Spinner label="embedding query, searching the archive…" />}

      {results && !loading && (
        <div className="space-y-4">
          <div className="text-xs text-ink/50">
            {results.results.length} document(s) ·{" "}
            {results.chunks_searched} chunks searched
          </div>
          {results.results.length === 0 && (
            <div className="rounded-lg border border-ink/10 bg-white p-6 text-sm text-ink/60">
              Nothing indexed matches. Upload documents first, or try different
              phrasing.
            </div>
          )}
          {results.results.map((doc) => (
            <div
              key={doc.doc_id}
              className="rounded-xl border border-ink/10 bg-white p-5 shadow-sm"
            >
              <div className="mb-1 flex items-center justify-between gap-3">
                <div className="font-semibold">{doc.filename}</div>
                <div className="shrink-0 text-xs font-bold text-brand">
                  {(doc.best_score * 100).toFixed(0)}% match
                </div>
              </div>
              <div className="mb-2 flex flex-wrap gap-1.5">
                {doc.department && <Badge>{doc.department}</Badge>}
                {doc.doc_type && <Badge tone="amber">{doc.doc_type}</Badge>}
                {doc.date && <Badge tone="plain">{doc.date}</Badge>}
              </div>
              {doc.summary && (
                <p className="mb-2 text-sm text-ink/70">{doc.summary}</p>
              )}
              {doc.snippets?.[0] && (
                <blockquote className="border-l-2 border-accent bg-paper px-3 py-2 text-xs text-ink/60">
                  …{doc.snippets[0].text}…
                </blockquote>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
