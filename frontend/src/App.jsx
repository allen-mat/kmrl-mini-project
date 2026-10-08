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

const canSee = (tab, user) =>
  !tab.minRole || (user && ROLE_RANK[user.role] >= ROLE_RANK[tab.minRole]);

const initialTab = () => {
  const h = window.location.hash.replace("#", "").split("/")[0];
  return TABS.some((t) => t.id === h) ? h : "search";
};

// Station-sign roundel, the mark of the app.
function Roundel({ size = 36 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 36 36" aria-hidden="true">
      <circle cx="18" cy="18" r="16" fill="none" stroke="#6fcab6" strokeWidth="3" />
      <rect x="4" y="15.5" width="28" height="5" rx="1" fill="#6fcab6" />
      <circle cx="18" cy="18" r="4.5" fill="#0b1614" stroke="#d8b26a" strokeWidth="2" />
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
    <div className="min-h-screen bg-paper font-sans text-ink lg:flex">
      <aside className="border-b border-line bg-paper lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between gap-3 px-5 pt-5 pb-4 lg:px-6 lg:pt-7 lg:pb-8">
          <div className="flex items-center gap-3">
            <Roundel />
            <div>
              <div className="display text-[26px] leading-none text-ink">
                Docket
              </div>
              <div className="mt-1 text-xs text-ink/45">Kochi Metro Rail</div>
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
                <span className="stop" aria-hidden="true" />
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
