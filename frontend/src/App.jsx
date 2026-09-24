import { useEffect, useState } from "react";
import { api, setToken } from "./api";
import SearchScreen from "./screens/SearchScreen";
import UploadScreen from "./screens/UploadScreen";
import AskScreen from "./screens/AskScreen";
import DocumentsScreen from "./screens/DocumentsScreen";
import InsightsScreen from "./screens/InsightsScreen";
import LoginScreen from "./screens/LoginScreen";
import RTIScreen from "./screens/RTIScreen";
import OrganizeScreen from "./screens/OrganizeScreen";
import SystemScreen from "./screens/SystemScreen";

const ROLE_RANK = { viewer: 0, officer: 1, admin: 2 };

const TABS = [
  {
    id: "search",
    label: "Search",
    note: "Semantic retrieval across scanned and digital records.",
  },
  {
    id: "ask",
    label: "Ask",
    note: "Grounded answers with citations from indexed documents.",
  },
  {
    id: "upload",
    label: "Upload",
    minRole: "officer",
    note: "Background ingestion for new records and engineering files.",
  },
  {
    id: "documents",
    label: "Documents",
    note: "Review the archive register, labels, and summaries.",
  },
  {
    id: "organize",
    label: "Organize",
    minRole: "officer",
    note: "Preview and apply consistent names across messy folders.",
  },
  {
    id: "rti",
    label: "RTI",
    minRole: "officer",
    note: "Draft Right-to-Information responses from local records.",
  },
  {
    id: "insights",
    label: "Insights",
    note: "Operational signals, review queues, and archive analytics.",
  },
  {
    id: "system",
    label: "System",
    note: "Model, index, adapter, and local deployment status.",
  },
];

const canSee = (tab, user) =>
  !tab.minRole || (user && ROLE_RANK[user.role] >= ROLE_RANK[tab.minRole]);

const initialTab = () => {
  const h = window.location.hash.replace("#", "");
  return TABS.some((t) => t.id === h) ? h : "search";
};

const initialTheme = () =>
  localStorage.getItem("kmrl.theme") ||
  (window.matchMedia?.("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light");

// Station-sign roundel, the mark of the app.
function Roundel() {
  return (
    <div className="flex h-10 w-10 items-center justify-center rounded-full border-[3px] border-white/85 bg-brand-dark font-display text-base font-bold text-white shadow-[0_0_0_5px_rgba(255,255,255,0.08)]">
      K
    </div>
  );
}

export default function App() {
  const [tab, setTabState] = useState(initialTab);
  const [health, setHealth] = useState(null);
  const [theme, setTheme] = useState(initialTheme);
  const [user, setUser] = useState(undefined); // undefined=checking, null=login

  const setTab = (id) => {
    window.location.hash = id;
    setTabState(id);
  };

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ status: "down" }));
    api.me().then(setUser).catch(() => setUser(null));
    const onLogout = () => setUser(null);
    window.addEventListener("kmrl:logout", onLogout);
    return () => window.removeEventListener("kmrl:logout", onLogout);
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    localStorage.setItem("kmrl.theme", theme);
  }, [theme]);

  function signOut() {
    setToken(null);
    setUser(null);
  }

  const llmOk = health?.llm_reachable;

  if (user === undefined) return null; // checking session
  if (user === null) {
    return (
      <div className="min-h-screen bg-paper px-6 font-sans text-ink">
        <LoginScreen onLogin={setUser} />
      </div>
    );
  }

  const visibleTabs = TABS.filter((t) => canSee(t, user));
  const activeTab = visibleTabs.some((t) => t.id === tab) ? tab : "search";

  return (
    <div className="min-h-screen bg-paper font-sans text-ink">
      <header className="relative overflow-hidden border-b border-white/10 bg-brand text-white">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(255,255,255,0.18),transparent_34%),linear-gradient(135deg,rgba(8,74,66,0.08),rgba(8,74,66,0.42))]" />
        <div className="relative mx-auto max-w-6xl px-6 py-4">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex items-center gap-3.5">
              <Roundel />
              <div>
                <div className="text-[10px] font-bold uppercase tracking-[0.22em] text-white/70">
                  Kochi Metro Rail Limited
                </div>
                <h1 className="font-display text-xl font-bold leading-tight sm:text-2xl">
                  Document Intelligence
                </h1>
                <p className="mt-0.5 text-xs text-white/70 sm:text-sm">
                  Local archive workspace
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs lg:justify-end">
              {!llmOk && health !== null && (
                <div className="inline-flex items-center gap-1.5 rounded-full bg-red-900/50 px-3 py-1.5 font-medium text-red-100">
                  <span className="h-2 w-2 rounded-full bg-red-300" />
                  LLM unavailable
                </div>
              )}
              <div className="inline-flex items-center gap-1.5 rounded-full bg-white/12 py-1 pl-3 pr-1 font-medium">
                {user.username}
                <span className="rounded-full bg-white/15 px-2 py-0.5 text-[10px] uppercase tracking-wide">
                  {user.role}
                </span>
              </div>
              <button
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                title={
                  theme === "dark"
                    ? "Switch to light mode"
                    : "Switch to dark mode"
                }
                className="rounded-full bg-white/10 px-3 py-1.5 font-medium hover:bg-white/18"
              >
                Theme: {theme}
              </button>
              <button
                onClick={signOut}
                title="Sign out"
                className="rounded-full bg-white/10 px-3 py-1.5 font-medium text-white/78 hover:bg-white/18 hover:text-white"
              >
                Sign out
              </button>
            </div>
          </div>
        </div>
      </header>

      <nav
        aria-label="Sections"
        className="border-b border-ink/10 bg-paper/75 backdrop-blur"
      >
        <div className="mx-auto max-w-6xl overflow-x-auto px-6 py-4">
          <div className="metro-nav">
            {visibleTabs.map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                aria-current={activeTab === t.id ? "page" : undefined}
                className="metro-stop"
              >
                <span className="dot" aria-hidden="true" />
                <span className="stop-label">{t.label}</span>
              </button>
            ))}
          </div>
        </div>
      </nav>

      <main className="mx-auto max-w-6xl px-6 py-8 lg:py-10">
        <div key={activeTab} className="page-enter">
          {activeTab === "search" && <SearchScreen />}
          {activeTab === "ask" && <AskScreen />}
          {activeTab === "upload" && <UploadScreen />}
          {activeTab === "documents" && <DocumentsScreen />}
          {activeTab === "organize" && <OrganizeScreen />}
          {activeTab === "rti" && <RTIScreen />}
          {activeTab === "insights" && <InsightsScreen />}
          {activeTab === "system" && <SystemScreen user={user} />}
        </div>
      </main>

      <footer className="mx-auto max-w-6xl px-6 pb-8 text-xs text-ink/40">
        Local-first · nothing leaves this machine · KMRL Mini Project 2026
      </footer>
    </div>
  );
}
