import { useState } from "react";
import { api, setToken } from "../api";

const DEMO_ROLES = [
  ["viewer", "search & ask only"],
  ["officer", "+ upload, organize, fix labels"],
  ["admin", "+ audit trail, user admin"],
];

export default function LoginScreen({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api.login(username.trim(), password);
      setToken(res.token);
      onLogin({ username: res.username, role: res.role });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-6xl items-center py-10">
      <div className="grid w-full gap-6 lg:grid-cols-[minmax(0,1.08fr)_minmax(22rem,0.82fr)]">
        <section className="hero-panel rounded-[2.5rem] p-7 text-white sm:p-10">
          <div className="flex items-center gap-4">
            <div className="flex h-16 w-16 items-center justify-center rounded-full border-4 border-white/80 bg-brand-dark font-display text-2xl font-bold text-white shadow-[0_0_0_8px_rgba(255,255,255,0.08)]">
              K
            </div>
            <div>
              <div className="text-[10px] font-bold uppercase tracking-[0.24em] text-white/64">
                Kochi Metro Rail Limited
              </div>
              <h1 className="font-display text-3xl font-bold sm:text-4xl">
                Document Intelligence
              </h1>
            </div>
          </div>

          <div className="mt-8 max-w-2xl">
            <div className="inline-flex rounded-full bg-white/12 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.22em] text-white/78">
              Local-first workspace
            </div>
            <p className="mt-4 text-base leading-7 text-white/78 sm:text-lg">
              Search scattered records by meaning, draft grounded answers with
              citations, and keep the archive organized without leaving this
              machine.
            </p>
          </div>

          <div className="mt-8 grid gap-3 sm:grid-cols-3">
            <div className="rounded-[1.6rem] border border-white/12 bg-white/10 p-4 backdrop-blur">
              <div className="text-[11px] font-semibold uppercase tracking-[0.18em] text-white/60">
                Retrieval
              </div>
              <div className="mt-2 text-sm font-semibold">
                Semantic archive search
              </div>
              <p className="mt-1 text-sm leading-6 text-white/68">
                Queries work on meaning, not exact filenames or keywords.
              </p>
            </div>
            <div className="rounded-[1.6rem] border border-white/12 bg-white/10 p-4 backdrop-blur">
              <div className="text-[11px] font-semibold uppercase tracking-[0.18em] text-white/60">
                Ingestion
              </div>
              <div className="mt-2 text-sm font-semibold">
                Background processing
              </div>
              <p className="mt-1 text-sm leading-6 text-white/68">
                Uploaded files are converted, classified, summarized, and
                indexed locally.
              </p>
            </div>
            <div className="rounded-[1.6rem] border border-white/12 bg-white/10 p-4 backdrop-blur">
              <div className="text-[11px] font-semibold uppercase tracking-[0.18em] text-white/60">
                Governance
              </div>
              <div className="mt-2 text-sm font-semibold">
                Role-based access
              </div>
              <p className="mt-1 text-sm leading-6 text-white/68">
                Viewer, officer, and admin roles keep archive operations clear.
              </p>
            </div>
          </div>
        </section>

        <section className="surface-panel rounded-[2.25rem] p-6 sm:p-8">
          <div className="mb-6">
            <div className="inline-flex rounded-full bg-brand/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.22em] text-brand">
              Sign in
            </div>
            <h2 className="mt-3 font-display text-2xl font-bold leading-tight">
              Open the archive console
            </h2>
            <p className="mt-2 text-sm leading-6 text-ink/58">
              Use one of the demo accounts below. Everything stays on this
              device, including the model, index, and processed documents.
            </p>
          </div>

          <form onSubmit={submit} className="space-y-4">
            <label className="block">
              <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.18em] text-ink/48">
                Username
              </span>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoFocus
                autoComplete="username"
                className="w-full rounded-2xl border border-ink/12 bg-paper/80 px-4 py-3 text-sm outline-none transition focus:border-brand focus:ring-2 focus:ring-brand/15"
              />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.18em] text-ink/48">
                Password
              </span>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                className="w-full rounded-2xl border border-ink/12 bg-paper/80 px-4 py-3 text-sm outline-none transition focus:border-brand focus:ring-2 focus:ring-brand/15"
              />
            </label>
            {error && (
              <div className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900">
                {error}
              </div>
            )}
            <button
              type="submit"
              disabled={busy || !username || !password}
              className="w-full rounded-2xl bg-brand py-3 text-sm font-semibold text-white transition-colors hover:bg-brand-dark disabled:opacity-40"
            >
              {busy ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <div className="mt-6 border-t border-ink/8 pt-6">
            <div className="mb-3 text-xs font-semibold uppercase tracking-[0.18em] text-ink/48">
              Demo accounts
            </div>
            <div className="space-y-2">
              {DEMO_ROLES.map(([role, what]) => (
                <div
                  key={role}
                  className="rounded-2xl border border-ink/8 bg-paper/65 px-4 py-3"
                >
                  <div className="font-mono text-sm font-medium text-brand">
                    {role} / {role}@2026
                  </div>
                  <div className="mt-1 text-sm text-ink/55">{what}</div>
                </div>
              ))}
            </div>
            <div className="mt-4 text-xs text-ink/42">
              Local-first operation. Nothing leaves this machine.
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
