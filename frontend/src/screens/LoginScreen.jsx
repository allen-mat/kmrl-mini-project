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
    <div className="mx-auto mt-16 max-w-sm">
      <div className="rounded-xl border border-ink/10 bg-surface p-8 shadow-sm">
        <div className="mb-1 text-[11px] font-bold uppercase tracking-[0.2em] text-brand">
          Kochi Metro Rail Limited
        </div>
        <h2 className="mb-6 text-xl font-bold">Sign in</h2>
        <form onSubmit={submit} className="space-y-3">
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="username"
            autoFocus
            className="w-full rounded-lg border border-ink/15 bg-paper px-4 py-2.5 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
          />
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="password"
            className="w-full rounded-lg border border-ink/15 bg-paper px-4 py-2.5 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
          />
          {error && <div className="text-xs text-red-600">{error}</div>}
          <button
            type="submit"
            disabled={busy || !username || !password}
            className="w-full rounded-lg bg-brand py-2.5 text-sm font-semibold text-white hover:bg-brand-dark disabled:opacity-40"
          >
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
        <div className="mt-6 border-t border-ink/10 pt-4 text-xs text-ink/50">
          <div className="mb-1 font-semibold text-ink/60">Demo accounts</div>
          {DEMO_ROLES.map(([role, what]) => (
            <div key={role}>
              <code className="text-brand">{role}</code> /{" "}
              <code>{role}@2026</code> — {what}
            </div>
          ))}
        </div>
      </div>
      <div className="mt-4 text-center text-xs text-ink/40">
        Local-first · nothing leaves this machine
      </div>
    </div>
  );
}
