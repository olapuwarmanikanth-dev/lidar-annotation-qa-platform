import { useEffect, useState, type FormEvent } from "react";
import { ApiError, request } from "../api/client";
import { shouldRetry, wantsPassword } from "../auth/demoAccess";
import { DemoPicker, WakingUp } from "../components/DemoPicker";
import { useAuth } from "../auth/AuthContext";

const DEMO_ACCOUNTS = ["admin", "reviewer", "annotator", "viewer"];

const OPTIONS = [
  { id: "guest", title: "Guest (read-only)", what: "Browse the synthetic LiDAR scenes, QA findings and the 3D viewer. Nothing can be changed." },
  { id: "reviewer", title: "Reviewer", what: "Reviews findings and accepts or rejects them." },
  { id: "annotator", title: "Annotator", what: "Fixes the annotations that QA flagged." },
  { id: "admin", title: "Admin", what: "Uploads datasets, runs QA and manages members." },
];

type Mode = "checking" | "guest" | "password";

export function LoginPage() {
  const { login, guestLogin } = useAuth();
  const [mode, setMode] = useState<Mode>(wantsPassword() ? "password" : "checking");

  useEffect(() => {
    if (wantsPassword()) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const check = (attempt: number) => {
      request<{ enabled: boolean }>("/api/v1/auth/guest").then(
        (r) => !cancelled && setMode(r.enabled ? "guest" : "password"),
        (err: unknown) => {
          if (cancelled) return;
          // A sleeping free-plan server answers 502/503 or not at all for up to a minute.
          if (shouldRetry(err instanceof ApiError ? err.status : 0, attempt)) timer = setTimeout(() => check(attempt + 1), 4000);
          else setMode("password");
        },
      );
    };
    check(1);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, []);

  async function guest() {
    setBusy(true);
    setError(null);
    try {
      await guestLogin();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }
  const [email, setEmail] = useState("reviewer@demo.local");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  }

  const intro = (
    <>
      <h1>LiDAR Annotation QA</h1>
        <p className="muted" id="login-help">
          Portfolio demo. Every dataset in this app is synthetic.
        </p>
    </>
  );

  if (mode === "checking")
    return (
      <div className="login-wrap">
        <div className="card login-card">
          {intro}
          <WakingUp />
        </div>
      </div>
    );

  if (mode === "guest")
    return (
      <div className="login-wrap">
        <div className="card login-card">
          {intro}
          <DemoPicker options={OPTIONS} busy={busy} error={error} onEnter={() => void guest()} />
        </div>
      </div>
    );

  return (
    <div className="login-wrap">
      <form className="card login-card" onSubmit={submit} noValidate aria-describedby="login-help">
        {intro}
        <label htmlFor="email">Email</label>
        <input
          id="email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
        {error && (
          <div className="field-error" role="alert">
            {error}
          </div>
        )}
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="muted small">
          Demo accounts: {DEMO_ACCOUNTS.map((r) => `${r}@demo.local`).join(", ")} — password from your{" "}
          <code>DEMO_PASSWORD</code> setting.
        </p>
      </form>
    </div>
  );
}
