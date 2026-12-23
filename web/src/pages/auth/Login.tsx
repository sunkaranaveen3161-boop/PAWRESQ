import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { authApi } from "../../api/endpoints";
import { homePath, useAuth } from "../../auth/AuthContext";
import { ErrorBox, Field } from "../../components/ui";
import { AuthShell } from "./AuthShell";

export function Login() {
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (user) return <Navigate to={homePath(user.role)} replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await authApi.login(email.trim(), password);
      signIn(res);
      navigate(from && from !== "/login" ? from : homePath(res.user.role), { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Welcome back" subtitle="Log in to report emergencies, respond to rescues or manage PAWRESQ.">
      <form onSubmit={submit} className="stack">
        <Field label="Email">
          <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
        </Field>
        <Field label="Password">
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </Field>
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Logging in…" : "Log in"}
        </button>
      </form>
      <div className="auth-links">
        <span>New here? <Link to="/register">Create an account</Link></span>
        <span>Want to help animals? <Link to="/register/rescuer">Join as a rescuer</Link></span>
      </div>
    </AuthShell>
  );
}
