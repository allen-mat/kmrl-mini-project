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
  { id: "search", label: "Search" },
  { id: "ask", label: "Ask" },
  { id: "upload", label: "Upload", minRole: "officer" },
  { id: "documents", label: "Documents" },
  { id: "organize", label: "Organize", minRole: "officer" },
  { id: "rti", label: "RTI", minRole: "officer" },
  { id: "insights", label: "Insights" },
  { id: "system", label: "System" },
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
      {/* header */}
      <header className="border-b border-black/10 bg-brand text-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div>
            <div className="text-[11px] font-bold uppercase tracking-[0.2em] text-accent">
              Kochi Metro Rail Limited
            </div>
            <h1 className="text-xl font-bold">Document Intelligence</h1>
          </div>
          <div className="flex items-center gap-3 text-right text-xs">
            <button
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              className="rounded-full bg-white/10 px-2.5 py-1.5 hover:bg-white/20"
            >
              {theme === "dark" ? "☀️" : "🌙"}
            </button>
            <div
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-medium ${
                health === null
                  ? "bg-white/10"
                  : llmOk
                    ? "bg-white/15 text-white"
                    : "bg-red-900/60 text-red-100"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  health === null
                    ? "bg-white/40"
                    : llmOk
                      ? "bg-accent"
                      : "bg-red-400"
                }`}
              />
              {health === null
                ? "checking…"
                : llmOk
                  ? `local LLM ready · ${health.model}`
                  : health.status === "down"
                    ? "backend unreachable"
                    : "LLM not running (ollama serve)"}
            </div>
          </div>
        </div>
        {/* tabs */}
        <nav className="mx-auto flex max-w-5xl gap-1 px-6">
          {visibleTabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`rounded-t-lg px-5 py-2.5 text-sm font-semibold transition-colors ${
                activeTab === t.id
                  ? "bg-paper text-brand"
                  : "text-white/70 hover:bg-white/10 hover:text-white"
              }`}
            >
              {t.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-8">
        {activeTab === "search" && <SearchScreen />}
        {activeTab === "ask" && <AskScreen />}
        {activeTab === "upload" && <UploadScreen />}
        {activeTab === "documents" && <DocumentsScreen />}
        {activeTab === "organize" && <OrganizeScreen />}
        {activeTab === "rti" && <RTIScreen />}
        {activeTab === "insights" && <InsightsScreen />}
        {activeTab === "system" && <SystemScreen user={user} />}
      </main>

      <footer className="mx-auto max-w-5xl px-6 pb-6 text-xs text-ink/40">
        Local-first · nothing leaves this machine · KMRL Mini Project 2026
      </footer>
    </div>
  );
}
