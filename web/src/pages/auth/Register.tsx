import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { ApiError, errorMessage } from "../../api/client";
import { authApi } from "../../api/endpoints";
import { homePath, useAuth } from "../../auth/AuthContext";
import { ErrorBox, Field } from "../../components/ui";
import { AuthShell, PASSWORD_HINT, passwordProblem, phoneProblem } from "./AuthShell";

export function Register() {
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", phone: "", password: "", confirm: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to={homePath(user.role)} replace />;
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (form.name.trim().length < 2) errs.name = "Enter your name (at least 2 characters)";
    const pp = phoneProblem(form.phone);
    if (pp) errs.phone = pp;
    const pw = passwordProblem(form.password);
    if (pw) errs.password = pw;
    if (form.password !== form.confirm) errs.confirm = "Passwords don't match";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    setError(null);
    try {
      const res = await authApi.register({
        name: form.name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || null,
        password: form.password,
      });
      signIn(res);
      navigate(homePath(res.user.role), { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.errors.length) setErrors(err.fieldErrors());
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Create your account" subtitle="Report animal emergencies, post lost or found pets and keep health records.">
      <form onSubmit={submit} className="stack" noValidate>
        <Field label="Full name" error={errors.name}>
          <input value={form.name} onChange={set("name")} autoComplete="name" maxLength={100} required />
        </Field>
        <Field label="Email" error={errors.email}>
          <input type="email" value={form.email} onChange={set("email")} autoComplete="email" required />
        </Field>
        <Field label="Phone (optional)" error={errors.phone} hint="Rescuers can call you about your reports">
          <input type="tel" value={form.phone} onChange={set("phone")} autoComplete="tel" placeholder="+91 98765 43210" />
        </Field>
        <div className="grid-2">
          <Field label="Password" error={errors.password} hint={PASSWORD_HINT}>
            <input type="password" value={form.password} onChange={set("password")} autoComplete="new-password" />
          </Field>
          <Field label="Confirm password" error={errors.confirm}>
            <input type="password" value={form.confirm} onChange={set("confirm")} autoComplete="new-password" />
          </Field>
        </div>
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Creating account…" : "Create account"}
        </button>
      </form>
      <div className="auth-links">
        <span>Already registered? <Link to="/login">Log in</Link></span>
        <span>Volunteer rescuer? <Link to="/register/rescuer">Register as a rescuer</Link></span>
      </div>
    </AuthShell>
  );
}
