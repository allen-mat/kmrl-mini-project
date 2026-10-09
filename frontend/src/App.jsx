import { useEffect, useState } from "react";
import { api, setToken } from "./api";
import { ActivityProvider } from "./activity";
import { useActivity } from "./activityState";
import ActivityScreen from "./screens/ActivityScreen";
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
    id: "activity",
    label: "Activity",
    minRole: "officer",
    note: "Live pipeline progress and system logs.",
  },
  {
    id: "system",
    label: "System",
    note: "Model, index, adapter, and local deployment status.",
  },
];

// Line icons for the sections (Lucide shapes, drawn inline so the app
// stays offline).
const ICONS = {
  search: <><circle cx="11" cy="11" r="7.5" /><path d="m20.5 20.5-4.2-4.2" /></>,
  ask: <path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z" />,
  upload: <><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><path d="m17 8-5-5-5 5" /><path d="M12 3v12" /></>,
  documents: <><path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" /><path d="M14 2v4a2 2 0 0 0 2 2h4" /><path d="M16 13H8M16 17H8M10 9H8" /></>,
  organize: <><path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z" /><path d="M8 13h8" /></>,
  rti: <><path d="M12 20h9" /><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z" /></>,
  insights: <><path d="M3 3v18h18" /><path d="M18 17V9M13 17V5M8 17v-3" /></>,
  activity: <path d="M22 12h-4l-3 9L9 3l-3 9H2" />,
  system: <><rect x="4" y="4" width="16" height="16" rx="2" /><rect x="9" y="9" width="6" height="6" /><path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2" /></>,
};

function NavIcon({ id }) {
  return (
    <svg
      className="nav-ico"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {ICONS[id]}
    </svg>
  );
}

const canSee = (tab, user) =>
  !tab.minRole || (user && ROLE_RANK[user.role] >= ROLE_RANK[tab.minRole]);

const initialTab = () => {
  const h = window.location.hash.replace("#", "").split("/")[0];
  return TABS.some((t) => t.id === h) ? h : "search";
};

// The mark: a "D" drawn as a metro loop in jade, its stem a track with
// one brass station on it, on a dark glass tile.
function Logo({ size = 36 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 36 36" aria-hidden="true" className="logo-mark">
      <defs>
        <linearGradient id="logo-tile" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#23272b" />
          <stop offset="1" stopColor="#0e1012" />
        </linearGradient>
        <linearGradient id="logo-line" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#a6ecdb" />
          <stop offset="1" stopColor="#4fb39e" />
        </linearGradient>
      </defs>
      <rect width="36" height="36" rx="10" fill="url(#logo-tile)" />
      <rect x=".5" y=".5" width="35" height="35" rx="9.5" fill="none" stroke="#fff" strokeOpacity=".12" />
      <path d="M12.5 9.5h5a8.5 8.5 0 0 1 0 17h-5z" fill="none" stroke="url(#logo-line)" strokeWidth="3" strokeLinejoin="round" />
      <circle cx="12.5" cy="18" r="3.4" fill="#e8c77f" stroke="#16191c" strokeWidth="2" />
    </svg>
  );
}

// Sidebar line under the model status: what the pipeline is doing now.
function PipelineStatus({ onOpen, inline = false }) {
  const activity = useActivity();
  if (!activity) return null;
  const running =
    activity.jobs.find((j) => j.status === "running") ||
    activity.jobs.find((j) => j.status === "enriching" && j.stage === "summarize");
  return (
    <button
      onClick={onOpen}
      className={`flex items-center gap-2 text-left text-[13px] text-ink/55 hover:text-ink ${
        inline ? "min-w-0 max-w-full" : "mt-2 w-full"
      }`}
    >
      <span
        className="live-dot shrink-0"
        data-off={!activity.connected}
        data-busy={activity.busy}
      />
      <span className="min-w-0 truncate">
        {!activity.connected
          ? "Live feed reconnecting…"
          : running
            ? `${running.status === "enriching" ? "Summarizing" : "Processing"} ${running.filename}`
            : activity.active
              ? `${activity.active} queued`
              : "Pipeline idle"}
      </span>
      {activity.active > 1 && running && (
        <span className="ml-auto shrink-0 tabular-nums text-ink/40">
          +{activity.active - 1}
        </span>
      )}
    </button>
  );
}

export default function App() {
  const [tab, setTabState] = useState(initialTab);
  const [health, setHealth] = useState(null);
  const [user, setUser] = useState(undefined); // undefined=checking, null=login

  const setTab = (id) => {
    window.location.hash = id;
    setTabState(id);
  };

  useEffect(() => {
    const check = () =>
      api.health().then(setHealth).catch(() => setHealth({ status: "down" }));
    check();
    // keep the model indicator honest if Ollama stops or starts mid-session
    const t = setInterval(check, 30000);
    api.me().then(setUser).catch(() => setUser(null));
    const onLogout = () => setUser(null);
    // back/forward and pasted #links switch sections too
    const onHash = () => setTabState(initialTab());
    window.addEventListener("kmrl:logout", onLogout);
    window.addEventListener("hashchange", onHash);
    return () => {
      clearInterval(t);
      window.removeEventListener("kmrl:logout", onLogout);
      window.removeEventListener("hashchange", onHash);
    };
  }, []);

  function signOut() {
    setToken(null);
    setUser(null);
  }

  // On phones the sections scroll sideways; keep the current one in view.
  useEffect(() => {
    document
      .querySelector('nav [aria-current="page"]')
      ?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [tab, user]);

  const llmOk = health?.llm_reachable;

  if (user === undefined) return null; // checking session
  if (user === null) return <LoginScreen onLogin={setUser} />;

  const visibleTabs = TABS.filter((t) => canSee(t, user));
  const seesActivity = ROLE_RANK[user.role] >= ROLE_RANK.officer;
  const activeTab = visibleTabs.some((t) => t.id === tab) ? tab : "search";

  // The backend's memory watchdog says when the machine is paging; answers
  // then take minutes instead of seconds, so say it where people look.
  const memoryTight = health?.memory?.tight;

  const status = (
    <div className="flex items-center gap-2 text-[13px] text-ink/55">
      <span
        className={`h-2 w-2 rounded-full ${
          health === null
            ? "bg-ink/30"
            : !llmOk
              ? "bg-danger"
              : memoryTight
                ? "bg-accent"
                : "bg-brand"
        }`}
      />
      {memoryTight
        ? "Memory low: close other apps"
        : health === null
        ? "Checking model…"
        : llmOk
          ? `${health.model || "Local model"} ready`
          : health?.status === "down"
            ? "Backend not reachable"
            : "Local model offline"}
    </div>
  );

  return (
    <ActivityProvider enabled={seesActivity}>
    <div className="min-h-screen font-sans text-ink lg:flex">
      <aside className="glass-rail relative z-10 border-b border-line lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between gap-3 px-5 pt-5 pb-4 lg:px-6 lg:pt-7 lg:pb-8">
          <div className="flex items-center gap-3">
            <Logo />
            <div>
              <div className="text-[21px] font-semibold leading-none tracking-[-0.03em] text-ink">
                Docket
              </div>
              <div className="mt-1.5 text-[11px] font-medium uppercase tracking-[0.14em] text-ink/40">
                Kochi Metro Rail
              </div>
            </div>
          </div>
          <button onClick={signOut} className="btn btn-quiet btn-sm lg:hidden">
            Sign out
          </button>
        </div>

        <nav
          aria-label="Sections"
          className="no-scrollbar overflow-x-auto px-3 pb-3 lg:flex-1 lg:overflow-visible lg:px-3 lg:pb-0"
        >
          <div className="route">
            {visibleTabs.map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                aria-current={activeTab === t.id ? "page" : undefined}
                title={t.note}
                className="station"
              >
                <NavIcon id={t.id} />
                {t.label}
              </button>
            ))}
          </div>
        </nav>

        <div className="hidden border-t border-line px-6 py-5 lg:block">
          {status}
          <PipelineStatus onOpen={() => setTab("activity")} />
          <div className="mt-4 flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="truncate text-sm font-medium">{user.username}</div>
              <div className="text-xs capitalize text-ink/45">{user.role}</div>
            </div>
            <button onClick={signOut} className="btn btn-quiet btn-sm">
              Sign out
            </button>
          </div>
          <p className="mt-4 text-xs leading-5 text-ink/35">
            Runs entirely on this machine. No document or query leaves it.
          </p>
        </div>
      </aside>

      <main className="min-w-0 flex-1">
        <div className="mx-auto max-w-[68rem] px-5 py-8 sm:px-8 lg:px-12 lg:py-12">
          <div className="mb-6 flex flex-wrap items-center gap-x-5 gap-y-1 lg:hidden">
            {status}
            <PipelineStatus inline onOpen={() => setTab("activity")} />
          </div>
          <div key={activeTab} className="page-enter">
            {activeTab === "search" && <SearchScreen user={user} />}
            {activeTab === "ask" && <AskScreen user={user} />}
            {activeTab === "upload" && <UploadScreen />}
            {activeTab === "documents" && <DocumentsScreen user={user} />}
            {activeTab === "organize" && <OrganizeScreen />}
            {activeTab === "rti" && <RTIScreen />}
            {activeTab === "insights" && <InsightsScreen />}
            {activeTab === "activity" && <ActivityScreen />}
            {activeTab === "system" && <SystemScreen user={user} />}
          </div>
        </div>
      </main>
    </div>
    </ActivityProvider>
  );
}
