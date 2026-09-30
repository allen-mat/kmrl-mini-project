import { useState } from "react";
import {
  ChatsCircle,
  FileArrowUp,
  MagnifyingGlass,
  Tag,
} from "@phosphor-icons/react";
import { api, setToken } from "../api";

const DEMO_ROLES = [
  ["viewer", "Search and ask"],
  ["officer", "Also upload, organize, RTI replies and label fixes"],
  ["admin", "Also the audit trail"],
];

// What happens to a document, in order.
const STEPS = [
  [FileArrowUp, "Read", "PDFs, scans, Word, Excel, email and CAD drawings"],
  [Tag, "Sort", "Department and document type, by a local language model"],
  [MagnifyingGlass, "Search", "By meaning, including text read from scans"],
  [ChatsCircle, "Answer", "Plain-language replies that cite their sources"],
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
      setError(
        /wrong|invalid|incorrect/i.test(err.message)
          ? "That username and password don't match. Check them and try again."
          : err.message,
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-dvh bg-paper text-ink lg:grid lg:grid-cols-[1.1fr_1fr]">
      <section className="flex flex-col justify-between gap-10 border-b border-line bg-surface px-6 py-10 sm:px-12 lg:border-r lg:border-b-0 lg:px-16 lg:py-14">
        <div className="flex items-center gap-2.5">
          <svg width="30" height="30" viewBox="0 0 36 36" aria-hidden="true" className="text-brand">
            <circle cx="18" cy="18" r="16" fill="none" stroke="currentColor" strokeWidth="3" />
            <rect x="4" y="15.5" width="28" height="5" rx="1" fill="currentColor" />
            <circle cx="18" cy="18" r="4.5" className="fill-surface" stroke="currentColor" strokeWidth="2" />
          </svg>
          <div>
            <div className="text-[15px] leading-tight font-semibold">Docket</div>
            <div className="text-xs text-ink/60">Kochi Metro Rail Limited</div>
          </div>
        </div>

        <div>
          <h1 className="max-w-md text-4xl font-semibold tracking-tight sm:text-[44px] sm:leading-[1.1]">
            Find any document by what it says.
          </h1>
          <p className="mt-4 max-w-md text-lg text-ink/65">
            Search the archive in plain words and get answers with sources.
            Everything runs on this machine.
          </p>

          <ol className="mt-10 grid max-w-lg gap-5 sm:grid-cols-2">
            {STEPS.map(([Icon, name, what]) => (
              <li key={name} className="flex gap-3">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-brand/10 text-brand">
                  <Icon size={19} />
                </span>
                <div>
                  <div className="font-medium">{name}</div>
                  <div className="text-[13px] text-ink/60">{what}</div>
                </div>
              </li>
            ))}
          </ol>
        </div>

        <div className="text-xs text-ink/50">
          RSET CSBS mini project, in association with KMRL
        </div>
      </section>

      <section className="flex items-center px-6 py-12 sm:px-12 lg:px-16">
        <div className="w-full max-w-sm">
          <h2 className="text-2xl font-semibold tracking-tight">Sign in</h2>
          <p className="mt-1 text-ink/65">
            Use your archive account, or a demo account below.
          </p>

          <form onSubmit={submit} className="mt-6 space-y-4">
            <label className="block">
              <span className="mb-1.5 block text-[13px] font-medium">Username</span>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoFocus
                autoComplete="username"
                className="field"
              />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-[13px] font-medium">Password</span>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                className="field"
              />
            </label>
            {error && (
              <div role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
                {error}
              </div>
            )}
            <button
              type="submit"
              disabled={busy || !username || !password}
              className="btn btn-primary w-full"
            >
              {busy ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <div className="mt-8">
            <div className="mb-2 text-[13px] font-medium">Demo accounts</div>
            <div className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
              {DEMO_ROLES.map(([role, what]) => (
                <button
                  key={role}
                  type="button"
                  onClick={() => {
                    setUsername(role);
                    setPassword(`${role}@2026`);
                  }}
                  className="flex w-full items-baseline justify-between gap-4 px-4 py-2.5 text-left transition-colors hover:bg-raised"
                >
                  <span className="font-mono text-[13px] font-medium text-brand-dark">{role}</span>
                  <span className="text-right text-xs text-ink/60">{what}</span>
                </button>
              ))}
            </div>
            <p className="mt-2 text-xs text-ink/55">Choosing one fills in its details.</p>
          </div>
        </div>
      </section>
    </div>
  );
}
