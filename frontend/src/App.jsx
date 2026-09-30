import { useEffect, useState } from "react";
import {
  ChartBar,
  ChatsCircle,
  Cpu,
  Files,
  Folders,
  MagnifyingGlass,
  Moon,
  Scales,
  SignOut,
  Sun,
  UploadSimple,
  WarningCircle,
} from "@phosphor-icons/react";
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

// Grouped by what people come to do. Tab ids are the URL hash, unchanged.
const GROUPS = [
  {
    title: "Find",
    tabs: [
      { id: "search", label: "Search", icon: MagnifyingGlass },
      { id: "ask", label: "Ask", icon: ChatsCircle },
    ],
  },
  {
    title: "Archive",
    tabs: [
      { id: "documents", label: "Documents", icon: Files },
      { id: "upload", label: "Upload", icon: UploadSimple, minRole: "officer" },
      { id: "organize", label: "Organize folders", icon: Folders, minRole: "officer" },
    ],
  },
  {
    title: "Tools",
    tabs: [{ id: "rti", label: "RTI replies", icon: Scales, minRole: "officer" }],
  },
  {
    title: "Overview",
    tabs: [
      { id: "insights", label: "Insights", icon: ChartBar },
      { id: "system", label: "System", icon: Cpu },
    ],
  },
];
const ALL_TABS = GROUPS.flatMap((g) => g.tabs);

const canSee = (tab, user) =>
  !tab.minRole || (user && ROLE_RANK[user.role] >= ROLE_RANK[tab.minRole]);

const initialTab = () => {
  const h = window.location.hash.replace("#", "");
  return ALL_TABS.some((t) => t.id === h) ? h : "search";
};

const THEME_KEY = "kmrl.theme";
const initialTheme = () => {
  try {
    const saved = localStorage.getItem(THEME_KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    /* storage blocked: fall back to the OS setting */
  }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
};

// The team's station roundel, drawn in the current accent colour.
function Roundel({ size = 30 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 36 36" aria-hidden="true" className="text-brand">
      <circle cx="18" cy="18" r="16" fill="none" stroke="currentColor" strokeWidth="3" />
      <rect x="4" y="15.5" width="28" height="5" rx="1" fill="currentColor" />
      <circle cx="18" cy="18" r="4.5" className="fill-surface" stroke="currentColor" strokeWidth="2" />
    </svg>
  );
}

export default function App() {
  const [tab, setTabState] = useState(initialTab);
  const [health, setHealth] = useState(null);
  const [user, setUser] = useState(undefined); // undefined=checking, null=login
  const [theme, setTheme] = useState(initialTheme);

  const setTab = (id) => {
    window.location.hash = id;
    setTabState(id);
  };

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ status: "down" }));
    api.me().then(setUser).catch(() => setUser(null));
    const onLogout = () => setUser(null);
    const onHash = () => setTabState(initialTab());
    window.addEventListener("kmrl:logout", onLogout);
    window.addEventListener("hashchange", onHash);
    return () => {
      window.removeEventListener("kmrl:logout", onLogout);
      window.removeEventListener("hashchange", onHash);
    };
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* not critical */
    }
  }, [theme]);

  function signOut() {
    setToken(null);
    setUser(null);
  }

  const toggleTheme = () => setTheme((t) => (t === "dark" ? "light" : "dark"));
  const ThemeIcon = theme === "dark" ? Sun : Moon;
  const themeLabel = theme === "dark" ? "Use light theme" : "Use dark theme";

  if (user === undefined) return null; // checking session
  if (user === null) return <LoginScreen onLogin={setUser} />;

  const groups = GROUPS.map((g) => ({
    ...g,
    tabs: g.tabs.filter((t) => canSee(t, user)),
  })).filter((g) => g.tabs.length);
  const visibleTabs = groups.flatMap((g) => g.tabs);
  const activeTab = visibleTabs.some((t) => t.id === tab) ? tab : "search";

  const llmDown = health !== null && !health.llm_reachable;
  const modelNotice = llmDown && (
    <div className="flex items-start gap-2 rounded-lg bg-danger/10 px-3 py-2 text-[13px] text-danger">
      <WarningCircle size={16} className="mt-0.5 shrink-0" />
      <span>Language model is offline. Search works; answers and summaries don't.</span>
    </div>
  );

  return (
    <div className="min-h-dvh bg-paper text-ink lg:grid lg:grid-cols-[240px_minmax(0,1fr)]">
      {/* Sidebar (desktop) */}
      <aside className="sticky top-0 hidden h-dvh flex-col border-r border-line bg-surface px-3 pt-5 pb-3 lg:flex">
        <div className="flex items-center gap-2.5 px-2 pb-4">
          <Roundel />
          <div>
            <div className="text-[15px] leading-tight font-semibold">Docket</div>
            <div className="text-xs text-ink/60">Kochi Metro Rail</div>
          </div>
        </div>

        <nav aria-label="Sections" className="flex-1 overflow-y-auto">
          {groups.map((g) => (
            <div key={g.title}>
              <div className="px-2.5 pt-4 pb-1 text-xs text-ink/50">{g.title}</div>
              {g.tabs.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id)}
                  aria-current={activeTab === t.id ? "page" : undefined}
                  className="nav-item"
                >
                  <t.icon weight={activeTab === t.id ? "fill" : "regular"} />
                  {t.label}
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className="space-y-2 border-t border-line pt-3">
          {modelNotice}
          <div className="flex items-center gap-2.5 px-1.5 py-1">
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-raised text-[13px] font-semibold uppercase">
              {user.username.slice(0, 1)}
            </span>
            <div className="min-w-0 flex-1">
              <div className="truncate text-[13.5px] font-medium">{user.username}</div>
              <div className="text-xs capitalize text-ink/60">{user.role}</div>
            </div>
            <button onClick={toggleTheme} className="btn btn-icon" title={themeLabel} aria-label={themeLabel}>
              <ThemeIcon size={18} />
            </button>
            <button onClick={signOut} className="btn btn-icon" title="Sign out" aria-label="Sign out">
              <SignOut size={18} />
            </button>
          </div>
        </div>
      </aside>

      {/* Top bar (phones and tablets) */}
      <div className="sticky top-0 z-30 border-b border-line bg-surface lg:hidden">
        <div className="flex items-center gap-2.5 px-4 pt-3">
          <Roundel size={26} />
          <div className="flex-1 font-semibold">Docket</div>
          <button onClick={toggleTheme} className="btn btn-icon" aria-label={themeLabel}>
            <ThemeIcon size={18} />
          </button>
          <button onClick={signOut} className="btn btn-icon" aria-label="Sign out">
            <SignOut size={18} />
          </button>
        </div>
        <nav aria-label="Sections" className="flex gap-1 overflow-x-auto px-3 py-2">
          {visibleTabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              aria-current={activeTab === t.id ? "page" : undefined}
              className="nav-item w-auto shrink-0"
            >
              <t.icon weight={activeTab === t.id ? "fill" : "regular"} />
              {t.label}
            </button>
          ))}
        </nav>
      </div>

      <main className="min-w-0">
        <div className="mx-auto max-w-[1140px] px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
          {modelNotice && <div className="mb-5 lg:hidden">{modelNotice}</div>}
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
        </div>
      </main>
    </div>
  );
}
