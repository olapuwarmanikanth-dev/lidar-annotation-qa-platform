import { useEffect, useState, type FormEvent } from "react";
import { request } from "../api/client";
import { useAuth } from "../auth/AuthContext";

const DEMO_ACCOUNTS = ["admin", "reviewer", "annotator", "viewer"];

export function LoginPage() {
  const { login, guestLogin } = useAuth();
  const [guestEnabled, setGuestEnabled] = useState(false);

  useEffect(() => {
    request<{ enabled: boolean }>("/api/v1/auth/guest").then(
      (r) => setGuestEnabled(r.enabled),
      () => setGuestEnabled(false),
    );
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

  return (
    <div className="login-wrap">
      <form className="card login-card" onSubmit={submit} noValidate aria-describedby="login-help">
        <h1>LiDAR Annotation QA</h1>
        <p className="muted" id="login-help">
          Portfolio demo. Every dataset in this app is synthetic.
        </p>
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
        {guestEnabled && (
          <div className="guest-entry">
            <button type="button" className="btn" disabled={busy} onClick={() => void guest()}>
              Explore as a guest (read-only)
            </button>
            <p className="muted small">
              No account needed. Browse the synthetic LiDAR scenes, QA findings and the 3D viewer. Nothing can be changed.
            </p>
          </div>
        )}
        <p className="muted small">
          Demo accounts: {DEMO_ACCOUNTS.map((r) => `${r}@demo.local`).join(", ")} — password from your{" "}
          <code>DEMO_PASSWORD</code> setting.
        </p>
      </form>
    </div>
  );
}
