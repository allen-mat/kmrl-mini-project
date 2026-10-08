import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Badge, ErrorBox, Meter, Mono, PageHeader, Spinner, DocLink } from "./ui";

// Per user: on a shared office machine one person's searches must not show
// up as suggestions for the next.
const recentKey = (user) => `kmrl.recentSearches.${user?.username || "anon"}`;

function loadRecent(user) {
  try {
    return JSON.parse(localStorage.getItem(recentKey(user))) || [];
  } catch {
    return [];
  }
}

// The last search per user, kept while the page is open, so opening a result
// and coming back (Back button, or the Search tab) shows the same results.
const lastSearch = new Map();

export default function SearchScreen({ user }) {
  const saved = lastSearch.get(user?.username);
  const [query, setQuery] = useState(saved?.query ?? "");
  const [dept, setDept] = useState(saved?.dept ?? "");
  const [taxonomy, setTaxonomy] = useState(null);
  const [results, setResults] = useState(saved?.results ?? null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [recent, setRecent] = useState(() => loadRecent(user));
  const [showWeak, setShowWeak] = useState(false);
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
      lastSearch.set(user?.username, { query: q, dept, results: res });
      setShowWeak(false);
      const next = [q, ...recent.filter((r) => r !== q)].slice(0, 6);
      setRecent(next);
      try {
        localStorage.setItem(recentKey(user), JSON.stringify(next));
      } catch {
        /* private window: recent searches just aren't kept */
      }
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

  const top = results?.results[0];

  return (
    <div>
      <PageHeader title="Search the archive">
        Describe what you are looking for in plain words. Results match by
        meaning, not keywords, and include text recovered from scanned PDFs.
      </PageHeader>

      <form
        onSubmit={runSearch}
        className="panel flex flex-col gap-2 p-2 focus-within:border-brand/40 sm:flex-row sm:items-center"
      >
        <div className="relative flex-1">
          <svg
            aria-hidden="true"
            viewBox="0 0 20 20"
            className="pointer-events-none absolute top-1/2 left-4 h-[18px] w-[18px] -translate-y-1/2 text-ink/40"
          >
            <circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" strokeWidth="1.6" />
            <path d="M13 13l4 4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search query"
            placeholder="Safety circulars about platform screen doors"
            className="w-full bg-transparent py-3.5 pr-10 pl-12 text-[16px] text-ink outline-none placeholder:text-ink/32"
          />
          <kbd className="absolute top-1/2 right-3 hidden -translate-y-1/2 rounded border border-line-strong px-1.5 font-mono text-[11px] text-ink/40 sm:block">
            /
          </kbd>
        </div>
        <select
          value={dept}
          onChange={(e) => setDept(e.target.value)}
          aria-label="Department"
          className="field sm:w-48"
        >
          <option value="">All departments</option>
          {taxonomy?.departments?.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="btn btn-primary py-3"
        >
          {loading ? "Searching…" : "Search"}
        </button>
      </form>

      {recent.length > 0 && !loading && (
        <div className="mt-4 flex flex-wrap items-center gap-x-1 gap-y-2 text-sm">
          <span className="mr-2 text-ink/40">Recent</span>
          {recent.map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => {
                setQuery(r);
                doSearch(r);
              }}
              className="rounded-md px-2 py-1 text-ink/65 hover:bg-raised hover:text-ink"
            >
              {r}
            </button>
          ))}
        </div>
      )}

      <div className="mt-8">
        {error && <ErrorBox message={error} />}
        {loading && <Spinner label="Searching the archive…" />}
      </div>

      {results && !loading && (
        <div>
          <div className="mb-4 flex flex-wrap items-baseline gap-x-6 gap-y-1 text-sm text-ink/50">
            <span>
              <span className="font-medium text-ink">
                {results.results.length}
              </span>{" "}
              document{results.results.length === 1 ? "" : "s"}
            </span>
            <span>
              {results.chunks_searched} passage{results.chunks_searched === 1 ? "" : "s"} ranked
              {results.took_ms != null &&
                ` in ${
                  results.took_ms < 1000
                    ? `${results.took_ms} ms`
                    : `${(results.took_ms / 1000).toFixed(1)} s`
                }`}
            </span>
            {top && (
              <span>
                best match{" "}
                <span className="font-medium text-ink">
                  {(top.best_score * 100).toFixed(0)}%
                </span>
              </span>
            )}
          </div>

          {results.results.length === 0 && (
            <div className="panel px-6 py-10 text-center">
              <p className="text-ink/70">Nothing in the archive matches that.</p>
              <p className="mt-1 text-sm text-ink/45">
                Try broader wording, clear the department filter, or upload the
                documents first.
              </p>
            </div>
          )}

          {results.weak_only && !showWeak && (
            <div className="panel px-6 py-10 text-center">
              <p className="text-ink/70">No document in the archive is a close match for that.</p>
              <p className="mt-1 text-sm text-ink/45">
                Try other wording, clear the department filter, or upload the
                documents first.
              </p>
              <button
                type="button"
                onClick={() => setShowWeak(true)}
                className="mt-4 text-sm text-ink/50 hover:text-brand"
              >
                Show the closest {results.results.length} anyway
              </button>
            </div>
          )}

          {results.results.length > 0 && (!results.weak_only || showWeak) && (
            <ol className="panel divide-y divide-line">
              {results.results.map((doc) => (
                <li key={doc.doc_id} className="px-5 py-5 sm:px-6">
                  <div className="flex gap-5">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                        <h3 className="truncate text-[16px] font-medium text-ink">
                          <DocLink id={doc.doc_id}>{doc.filename}</DocLink>
                        </h3>
                        {doc === top && !doc.weak && (
                          <span className="text-xs font-medium text-accent">
                            Best match
                          </span>
                        )}
                        {doc.weak && (
                          <span className="text-xs text-ink/40">Weak match</span>
                        )}
                      </div>
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        {doc.department && <Badge>{doc.department}</Badge>}
                        {doc.doc_type && <Badge tone="plain">{doc.doc_type}</Badge>}
                        {doc.date && (
                          <span className="ml-1 text-xs text-ink/45">
                            {doc.date}
                          </span>
                        )}
                      </div>
                      {doc.summary && (
                        <p className="mt-3 max-w-3xl text-sm leading-6 text-ink/65">
                          {doc.summary}
                        </p>
                      )}
                      {doc.snippets?.[0] && (
                        <blockquote className="mt-3 max-w-3xl border-l-2 border-brand/40 pl-4 text-sm leading-6 text-ink/50 italic">
                          …{doc.snippets[0].text}…
                        </blockquote>
                      )}
                    </div>
                    <div className="hidden shrink-0 sm:block">
                      <Meter
                        value={doc.best_score}
                        tone={doc === top ? "accent" : "brand"}
                      />
                    </div>
                  </div>
                  <div className="mt-3 text-xs text-ink/45 sm:hidden">
                    <Mono>{(doc.best_score * 100).toFixed(0)}%</Mono> similarity
                  </div>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </div>
  );
}
