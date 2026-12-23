import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError, errorMessage } from "../../api/client";
import { usersApi } from "../../api/endpoints";
import { useAuth } from "../../auth/AuthContext";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErrorBox, Field, KeyValue, PageHeader } from "../../components/ui";
import { formatDateTime, label } from "../../utils/format";
import { PASSWORD_HINT, passwordProblem, phoneProblem } from "../auth/AuthShell";

export function Profile() {
  const { user, setUser, signOut } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [name, setName] = useState(user!.name);
  const [phone, setPhone] = useState(user!.phone ?? "");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [pw, setPw] = useState({ current: "", next: "", confirm: "" });
  const [pwErrors, setPwErrors] = useState<Record<string, string>>({});
  const [pwError, setPwError] = useState<string | null>(null);
  const [pwBusy, setPwBusy] = useState(false);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (name.trim().length < 2) errs.name = "At least 2 characters";
    const pp = phoneProblem(phone, user!.role === "RESCUER");
    if (pp) errs.phone = pp;
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      const u = await usersApi.updateMe({ name: name.trim(), phone: phone.trim() || null });
      setUser(u);
      toast("Profile saved");
    } catch (err) {
      if (err instanceof ApiError && err.errors.length) setErrors(err.fieldErrors());
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  };

  const changePassword = async (e: FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!pw.current) errs.current = "Enter your current password";
    const p = passwordProblem(pw.next);
    if (p) errs.next = p;
    if (pw.next !== pw.confirm) errs.confirm = "Passwords don't match";
    setPwErrors(errs);
    setPwError(null);
    if (Object.keys(errs).length) return;
    setPwBusy(true);
    try {
      await usersApi.changePassword(pw.current, pw.next);
      toast("Password changed. Please log in with your new password.");
      await signOut(); // the change ends every session, this one included
      navigate("/login", { replace: true });
    } catch (err) {
      setPwError(errorMessage(err));
    } finally {
      setPwBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="My profile" subtitle="Your account details" />
      <div className="grid-2 align-start">
        <Card title="Account">
          <KeyValue
            items={[
              ["Email", user!.email],
              ["Role", label(user!.role)],
              ["Status", <Badge value={user!.account_status} />],
              ["Member since", formatDateTime(user!.created_at)],
            ]}
          />
          {user!.role === "RESCUER" && (
            <p className="mt">
              <Link to="/rescuer/profile">Rescuer profile, approval and animal types →</Link>
            </p>
          )}
          <form onSubmit={save} className="stack mt" noValidate>
            <Field label="Name" error={errors.name}>
              <input value={name} onChange={(e) => setName(e.target.value)} maxLength={100} />
            </Field>
            <Field label={user!.role === "RESCUER" ? "Phone" : "Phone (optional)"} error={errors.phone}>
              <input type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </Field>
            <div>
              <button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>
            </div>
          </form>
        </Card>
        <Card title="Change password">
          <form onSubmit={changePassword} className="stack" noValidate>
            <Field label="Current password" error={pwErrors.current}>
              <input type="password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} />
            </Field>
            <Field label="New password" error={pwErrors.next} hint={PASSWORD_HINT}>
              <input type="password" autoComplete="new-password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} />
            </Field>
            <Field label="Confirm new password" error={pwErrors.confirm}>
              <input type="password" autoComplete="new-password" value={pw.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} />
            </Field>
            <ErrorBox error={pwError} />
            <div>
              <button className="btn btn-primary" disabled={pwBusy}>{pwBusy ? "Changing…" : "Change password"}</button>
            </div>
          </form>
        </Card>
      </div>
    </>
  );
}
