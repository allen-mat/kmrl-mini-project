import { useEffect, useRef, useState } from "react";
import {
  ClockCounterClockwise,
  FileMagnifyingGlass,
  MagnifyingGlass,
  TextAa,
  Buildings,
  ScanSmiley,
} from "@phosphor-icons/react";
import { api } from "../api";
import DocumentDetail from "./DocumentDetail";
import { Badge, EmptyState, ErrorBox, PageHeader, SkeletonRows, pct } from "./ui";

const RECENT_KEY = "kmrl.recentSearches";

function loadRecent() {
  try {
    return JSON.parse(localStorage.getItem(RECENT_KEY)) || [];
  } catch {
    return [];
  }
}

const TIPS = [
  [TextAa, "Write it like a question", "“Safety circulars about platform doors” works better than a file name."],
  [Buildings, "Name the department", "Or pick it from the list to search one department only."],
  [ScanSmiley, "Scans are included", "Text read from scanned PDFs and images is searched too."],
];

export default function SearchScreen() {
  const [query, setQuery] = useState("");
  const [dept, setDept] = useState("");
  const [taxonomy, setTaxonomy] = useState(null);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [recent, setRecent] = useState(loadRecent);
  const [selected, setSelected] = useState(null);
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
      try {
        localStorage.setItem(RECENT_KEY, JSON.stringify(next));
      } catch {
        /* not critical */
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function open(docId) {
    try {
      setSelected(await api.document(docId));
    } catch (e) {
      setError(e.message);
    }
  }

  const list = results?.results || [];
  const top = list[0];

  return (
    <div>
      <PageHeader title="Search">
        Describe what you need in plain words. Results match by meaning, including
        text read from scanned PDFs.
      </PageHeader>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          doSearch(query);
        }}
        className="flex flex-col gap-2 sm:flex-row"
      >
        <label className="relative flex-1">
          <MagnifyingGlass
            size={20}
            className="pointer-events-none absolute top-1/2 left-4 -translate-y-1/2 text-ink/50"
          />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search query"
            placeholder="Safety circulars about platform screen doors"
            className="field h-[52px] rounded-xl pr-12 pl-12 text-base shadow-[0_1px_2px_rgba(20,36,32,0.04)]"
          />
          <kbd className="kbd absolute top-1/2 right-4 hidden -translate-y-1/2 sm:block">/</kbd>
        </label>
        <select
          value={dept}
          onChange={(e) => setDept(e.target.value)}
          aria-label="Department"
          className="field h-[52px] rounded-xl sm:w-52"
        >
          <option value="">All departments</option>
          {taxonomy?.departments?.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="btn btn-primary h-[52px] rounded-xl px-6"
        >
          {loading ? "Searching…" : "Search"}
        </button>
      </form>

      {recent.length > 0 && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="text-[13px] text-ink/50">Recent</span>
          {recent.map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => {
                setQuery(r);
                doSearch(r);
              }}
              className="inline-flex h-[30px] items-center gap-1.5 rounded-lg border border-line bg-surface px-3 text-[13px] text-ink/70 transition-colors hover:border-line-strong hover:text-ink"
            >
              <ClockCounterClockwise size={14} />
              {r}
            </button>
          ))}
        </div>
      )}

      <div className="mt-6">
        {error && <ErrorBox message={error} />}
        {loading && <SkeletonRows rows={3} />}
      </div>

      {!results && !loading && (
        <div className="panel grid overflow-hidden sm:grid-cols-3">
          {TIPS.map(([Icon, title, text], i) => (
            <div
              key={title}
              className={`p-5 ${i > 0 ? "border-t border-line sm:border-t-0 sm:border-l" : ""}`}
            >
              <Icon size={22} className="text-brand" />
              <div className="mt-2 font-medium">{title}</div>
              <p className="mt-0.5 text-[13px] text-ink/60">{text}</p>
            </div>
          ))}
        </div>
      )}

      {results && !loading && (
        <div>
          <div className="mb-2.5 flex flex-wrap justify-between gap-2 px-0.5 text-[13px] text-ink/60">
            <span>
              {list.length} document{list.length === 1 ? "" : "s"} found
              {top && `, best match ${pct(top.best_score)}`}
            </span>
            <span>{results.chunks_searched} passages searched</span>
          </div>

          {list.length === 0 ? (
            <div className="panel">
              <EmptyState icon={FileMagnifyingGlass} title="Nothing matches that yet">
                Try broader wording, clear the department filter, or upload the
                documents first.
              </EmptyState>
            </div>
          ) : (
            <ol className="panel divide-y divide-line">
              {list.map((doc) => (
                <li key={doc.doc_id}>
                  <button
                    onClick={() => open(doc.doc_id)}
                    className="group grid w-full grid-cols-[minmax(0,1fr)_auto] gap-x-6 gap-y-2 px-5 py-4 text-left transition-colors hover:bg-raised/50"
                  >
                    <div className="min-w-0">
                      <div className="truncate text-[15px] font-semibold group-hover:text-brand">
                        {doc.filename}
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[13px] text-ink/60">
                        {doc.department && <Badge>{doc.department}</Badge>}
                        {doc.doc_type && <Badge tone="plain">{doc.doc_type}</Badge>}
                        {doc.date && <span className="ml-0.5">{doc.date}</span>}
                      </div>
                    </div>
                    <div className="text-right text-[13px] text-ink/60">
                      <div className="text-lg font-semibold text-ink tabular-nums">
                        {pct(doc.best_score)}
                      </div>
                      match
                    </div>
                    {doc.summary && (
                      <p className="col-span-2 max-w-[78ch] text-ink/85">{doc.summary}</p>
                    )}
                    {doc.snippets?.[0] && (
                      <p className="col-span-2 line-clamp-3 rounded-lg bg-raised px-3.5 py-2.5 text-[13.5px] text-ink/70">
                        …{doc.snippets[0].text}…
                      </p>
                    )}
                  </button>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}

      {selected && (
        <DocumentDetail key={selected.doc_id} doc={selected} onClose={() => setSelected(null)} />
      )}
    </div>
  );
}
