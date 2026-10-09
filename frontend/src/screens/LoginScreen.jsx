import { useState } from "react";
import { api, setToken } from "../api";

const DEMO_ROLES = [
  ["viewer", "Search and ask"],
  ["officer", "Also upload, organize, draft RTI replies, fix labels"],
  ["admin", "Also the audit trail"],
];

// The route line again, drawn large: each station is one thing the archive
// does, in the order a record moves through it.
const STOPS = [
  ["Ingest", "PDFs, scans, Word, Excel, email and CAD drawings"],
  ["Classify", "Department and document type, by a local language model"],
  ["Search", "By meaning, including text recovered from scans"],
  ["Answer", "Grounded replies that cite the records they came from"],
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
    <div className="min-h-screen font-sans text-ink lg:grid lg:grid-cols-[1.15fr_1fr]">
      {/* on phones: name and one line, then straight to the sign-in form */}
      <section className="glass-rail flex flex-col justify-between border-b border-line px-6 pt-8 pb-6 sm:px-12 sm:py-10 lg:border-b-0 lg:border-r lg:px-16 lg:py-14">
        <div className="flex items-center gap-3 text-sm text-ink/50">
          <img src="/favicon.svg" alt="" width="32" height="32" className="logo-mark" />
          Kochi Metro Rail Limited
        </div>

        <div className="mt-6 sm:my-12 lg:my-0">
          <h1 className="display display-glow text-[48px] sm:text-[76px]">Docket</h1>
          <p className="mt-3 max-w-md text-base leading-relaxed text-ink/62 sm:mt-5 sm:text-lg">
            The document archive, searchable by meaning and answerable in plain
            language. Everything runs on this machine.
          </p>

          <ol className="relative mt-12 hidden max-w-md space-y-6 sm:block">
            <span
              aria-hidden="true"
              className="absolute top-2 bottom-2 left-[7px] w-[2px] rounded bg-brand/25"
            />
            {STOPS.map(([name, what]) => (
              <li key={name} className="relative flex gap-5">
                <span
                  aria-hidden="true"
                  className="relative z-10 mt-1 h-4 w-4 shrink-0 rounded-full border-2 border-brand bg-paper"
                />
                <div>
                  <div className="font-medium text-ink">{name}</div>
                  <div className="mt-0.5 text-sm text-ink/50">{what}</div>
                </div>
              </li>
            ))}
          </ol>
        </div>

        <div className="hidden text-xs text-ink/35 sm:block">
          RSET CSBS mini project, in association with KMRL
        </div>
      </section>

      <section className="flex items-center px-6 py-8 sm:px-12 sm:py-12 lg:px-16">
        <div className="panel w-full max-w-sm p-7 sm:p-8">
          <h2 className="display text-[28px]">Sign in</h2>
          <p className="mt-2 text-sm text-ink/55">
            Use your archive account, or one of the demo accounts below.
          </p>

          <form onSubmit={submit} className="mt-8 space-y-4">
            <label className="block">
              <span className="label mb-1.5 block">Username</span>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoFocus
                autoComplete="username"
                className="field"
              />
            </label>
            <label className="block">
              <span className="label mb-1.5 block">Password</span>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                className="field"
              />
            </label>
            {error && (
              <div role="alert" className="text-sm text-danger">
                {error}
              </div>
            )}
            <button
              type="submit"
              disabled={busy || !username || !password}
              className="btn btn-primary w-full py-3"
            >
              {busy ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <div className="mt-10">
            <div className="label mb-2">Demo accounts</div>
            <div className="divide-y divide-line rounded-xl border border-line">
              {DEMO_ROLES.map(([role, what]) => (
                <button
                  key={role}
                  type="button"
                  onClick={() => {
                    setUsername(role);
                    setPassword(`${role}@2026`);
                  }}
                  className="flex w-full items-baseline justify-between gap-4 px-4 py-3 text-left transition-colors first:rounded-t-xl last:rounded-b-xl hover:bg-raised"
                >
                  <span className="font-mono text-[13px] text-brand">
                    {role}
                  </span>
                  <span className="text-right text-xs text-ink/45">{what}</span>
                </button>
              ))}
            </div>
            <p className="mt-2 text-xs text-ink/35">
              Choosing one fills in its credentials.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
