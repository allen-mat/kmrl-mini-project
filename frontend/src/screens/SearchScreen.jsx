import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import {
  Badge,
  ErrorBox,
  Mono,
  PageHeader,
  SectionCard,
  Spinner,
  StatCard,
} from "./ui";

const RECENT_KEY = "kmrl.recentSearches";

function loadRecent() {
  try {
    return JSON.parse(localStorage.getItem(RECENT_KEY)) || [];
  } catch {
    return [];
  }
}

export default function SearchScreen() {
  const [query, setQuery] = useState("");
  const [dept, setDept] = useState("");
  const [taxonomy, setTaxonomy] = useState(null);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [recent, setRecent] = useState(loadRecent);
  const inputRef = useRef(null);

  useEffect(() => {
    api.documents().then(setTaxonomy).catch(() => {});
    // "/" focuses the search box from anywhere on the screen
    function onKey(e) {
      const tag = e.target.tagName;
      if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(tag)) {
        e.preventDefault();
        inputRef.current?.focus();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  async function doSearch(value) {
    const q = value.trim();
    if (!q) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.search(q, { department: dept || undefined });
      setResults(res);
      const next = [q, ...recent.filter((r) => r !== q)].slice(0, 6);
      setRecent(next);
      localStorage.setItem(RECENT_KEY, JSON.stringify(next));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function runSearch(e) {
    e?.preventDefault();
    doSearch(query);
  }

  return (
    <div>
      <PageHeader title="Search the archive" eyebrow="Semantic retrieval">
        Ask in natural language — results match by <em>meaning</em>, not
        keywords, including text recovered from scanned PDFs.
      </PageHeader>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.45fr)_minmax(18rem,0.9fr)]">
        <SectionCard
          title="Run a query"
          eyebrow="Query desk"
          description="Use plain language. The search index understands departments, document types, and OCR'd text from scanned files."
        >
          <form onSubmit={runSearch} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.18em] text-ink/48">
                Search prompt
              </label>
              <input
                ref={inputRef}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder='e.g. "safety circulars about platform doors"'
                className="w-full rounded-2xl border border-ink/12 bg-paper/75 px-4 py-3.5 text-sm outline-none transition focus:border-brand focus:ring-2 focus:ring-brand/15"
              />
              <div className="mt-2 text-xs text-ink/44">
                Press <Mono>/</Mono> anywhere on this page to focus the search
                box.
              </div>
            </div>

            <div className="flex flex-col gap-3 sm:flex-row">
              <label className="flex-1">
                <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.18em] text-ink/48">
                  Department filter
                </span>
                <select
                  value={dept}
                  onChange={(e) => setDept(e.target.value)}
                  className="w-full rounded-2xl border border-ink/12 bg-paper/75 px-4 py-3 text-sm"
                >
                  <option value="">All departments</option>
                  {taxonomy?.departments?.map((d) => (
                    <option key={d}>{d}</option>
                  ))}
                </select>
              </label>
              <button
                type="submit"
                disabled={loading || !query.trim()}
                className="rounded-2xl bg-brand px-6 py-3 text-sm font-semibold text-white hover:bg-brand-dark disabled:opacity-40 sm:self-end"
              >
                {loading ? "Searching…" : "Search archive"}
              </button>
            </div>
          </form>

          {recent.length > 0 && !loading && (
            <div className="mt-5 border-t border-ink/8 pt-4">
              <div className="mb-2 text-xs font-semibold uppercase tracking-[0.18em] text-ink/42">
                Recent searches
              </div>
              <div className="flex flex-wrap gap-2">
                {recent.map((r) => (
                  <button
                    key={r}
                    type="button"
                    onClick={() => {
                      setQuery(r);
                      doSearch(r);
                    }}
                    className="rounded-full border border-ink/10 bg-paper/80 px-3 py-1.5 text-xs text-ink/68 hover:border-brand hover:text-brand"
                  >
                    {r}
                  </button>
                ))}
              </div>
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="Search notes"
          eyebrow="Field guide"
          description="A few cues for better results from the local index."
        >
          <div className="space-y-3 text-sm text-ink/62">
            <div className="rounded-2xl border border-ink/8 bg-paper/65 p-4">
              Mention the subject, file type, or department when you know it.
            </div>
            <div className="rounded-2xl border border-ink/8 bg-paper/65 p-4">
              Broader phrases surface related records even when filenames are
              inconsistent.
            </div>
            <div className="rounded-2xl border border-ink/8 bg-paper/65 p-4">
              OCR text from scanned PDFs is indexed too, so searches can match
              paper-origin documents.
            </div>
          </div>
        </SectionCard>
      </div>

      {error && <ErrorBox message={error} />}
      {loading && <Spinner label="embedding query, searching the archive…" />}

      {results && !loading && (
        <div className="mt-5 space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <StatCard
              value={results.results.length}
              label="matching documents"
              tone="teal"
            />
            <StatCard
              value={results.chunks_searched}
              label="chunks searched"
              tone="plain"
            />
            <StatCard
              value={
                results.results[0]
                  ? `${(results.results[0].best_score * 100).toFixed(0)}%`
                  : "0%"
              }
              label="top similarity"
              tone="amber"
            />
          </div>

          {results.results.length === 0 && (
            <SectionCard
              title="No matching documents yet"
              eyebrow="Result set"
              description="Upload files first, or try broader phrasing and fewer constraints."
            >
              Nothing indexed matches. Upload documents first, or try different
              phrasing.
            </SectionCard>
          )}
          {results.results.map((doc) => (
            <article
              key={doc.doc_id}
              className="surface-panel rounded-[1.75rem] p-5 sm:p-6"
            >
              <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    {doc === results.results[0] && <Badge>Top match</Badge>}
                    <h3 className="truncate text-lg font-semibold">
                      {doc.filename}
                    </h3>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {doc.department && <Badge>{doc.department}</Badge>}
                    {doc.doc_type && <Badge tone="amber">{doc.doc_type}</Badge>}
                    {doc.date && <Badge tone="plain">{doc.date}</Badge>}
                  </div>
                </div>
                <div className="shrink-0 rounded-2xl border border-brand/10 bg-brand/6 px-4 py-3 text-right">
                  <div className="text-[11px] font-semibold uppercase tracking-[0.18em] text-ink/42">
                    Similarity
                  </div>
                  <Mono className="mt-1 text-2xl font-semibold text-brand">
                    {(doc.best_score * 100).toFixed(0)}%
                  </Mono>
                </div>
              </div>

              {doc.summary && (
                <p className="mt-4 text-sm leading-6 text-ink/68">
                  {doc.summary}
                </p>
              )}
              {doc.snippets?.[0] && (
                <blockquote className="mt-4 rounded-2xl border border-accent/22 bg-accent/8 px-4 py-3 text-sm leading-6 text-ink/62">
                  <div className="mb-1 text-[11px] font-semibold uppercase tracking-[0.18em] text-ink/42">
                    Evidence snippet
                  </div>
                  …{doc.snippets[0].text}…
                </blockquote>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
