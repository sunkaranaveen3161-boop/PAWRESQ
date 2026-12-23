import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { ApiError, errorMessage } from "../../api/client";
import { authApi } from "../../api/endpoints";
import { ANIMAL_TYPES, type AnimalType } from "../../api/types";
import { homePath, useAuth } from "../../auth/AuthContext";
import { ErrorBox, Field } from "../../components/ui";
import { getPosition } from "../../hooks/useGeolocation";
import { label } from "../../utils/format";
import { AuthShell, PASSWORD_HINT, passwordProblem, phoneProblem } from "./AuthShell";

export function AnimalTypeChecks({ value, onChange }: { value: AnimalType[]; onChange: (v: AnimalType[]) => void }) {
  return (
    <div className="chips">
      {ANIMAL_TYPES.map((t) => (
        <label key={t} className={`chip ${value.includes(t) ? "chip-on" : ""}`}>
          <input
            type="checkbox"
            checked={value.includes(t)}
            onChange={(e) => onChange(e.target.checked ? [...value, t] : value.filter((x) => x !== t))}
          />
          {label(t)}
        </label>
      ))}
    </div>
  );
}

export function RegisterRescuer() {
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", phone: "", password: "", confirm: "", experience: "", address: "" });
  const [types, setTypes] = useState<AnimalType[]>(["DOG", "CAT"]);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to={homePath(user.role)} replace />;
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm({ ...form, [k]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (form.name.trim().length < 2) errs.name = "Enter your name (at least 2 characters)";
    const pp = phoneProblem(form.phone, true);
    if (pp) errs.phone = pp;
    const pw = passwordProblem(form.password);
    if (pw) errs.password = pw;
    if (form.password !== form.confirm) errs.confirm = "Passwords don't match";
    if (!types.length) errs.supported_animal_types = "Choose at least one animal type";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    setError(null);
    try {
      let coords: { latitude?: number; longitude?: number } = {};
      try {
        const p = await getPosition();
        coords = { latitude: p.latitude, longitude: p.longitude };
      } catch {
        /* optional: location is sent again when the rescuer goes available */
      }
      const res = await authApi.registerRescuer({
        name: form.name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        password: form.password,
        experience: form.experience.trim() || null,
        address: form.address.trim() || null,
        supported_animal_types: types,
        ...coords,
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
    <AuthShell title="Join as a rescuer" subtitle="An admin reviews every application. Once approved, you can go available and receive rescue requests near you.">
      <form onSubmit={submit} className="stack" noValidate>
        <div className="grid-2">
          <Field label="Full name" error={errors.name}>
            <input value={form.name} onChange={set("name")} autoComplete="name" maxLength={100} />
          </Field>
          <Field label="Phone" error={errors.phone} hint="Shared with the reporter once you accept a case">
            <input type="tel" value={form.phone} onChange={set("phone")} autoComplete="tel" placeholder="+91 98765 43210" />
          </Field>
        </div>
        <Field label="Email" error={errors.email}>
          <input type="email" value={form.email} onChange={set("email")} autoComplete="email" />
        </Field>
        <div className="grid-2">
          <Field label="Password" error={errors.password} hint={PASSWORD_HINT}>
            <input type="password" value={form.password} onChange={set("password")} autoComplete="new-password" />
          </Field>
          <Field label="Confirm password" error={errors.confirm}>
            <input type="password" value={form.confirm} onChange={set("confirm")} autoComplete="new-password" />
          </Field>
        </div>
        <Field label="Animals you can handle" error={errors.supported_animal_types}>
          <AnimalTypeChecks value={types} onChange={setTypes} />
        </Field>
        <Field label="Experience (optional)" error={errors.experience}>
          <textarea rows={2} value={form.experience} onChange={set("experience")} maxLength={1000} placeholder="e.g. 2 years volunteering with a street-dog shelter" />
        </Field>
        <Field label="Area / address (optional)" error={errors.address}>
          <input value={form.address} onChange={set("address")} maxLength={255} />
        </Field>
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Submitting…" : "Submit application"}
        </button>
      </form>
      <div className="auth-links">
        <span>Already registered? <Link to="/login">Log in</Link></span>
      </div>
    </AuthShell>
  );
}
