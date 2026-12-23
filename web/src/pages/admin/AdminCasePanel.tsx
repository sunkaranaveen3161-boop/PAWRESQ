// Admin intervention on a case: assign / reassign a rescuer, ask nearby rescuers again, close, history.
import { useState } from "react";
import { errorMessage } from "../../api/client";
import { adminApi, emergencyApi } from "../../api/endpoints";
import type { AvailableRescuer, EmergencyDetail, EmergencyStatus } from "../../api/types";
import { useToast } from "../../components/Toast";
import { Badge, Card, Empty, ErrorBox, Field, Modal, PromptDialog, Spinner } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { formatDateTime, formatKm } from "../../utils/format";

const NEEDS_RESCUER: EmergencyStatus[] = ["AWAITING_RESCUER", "UNDER_REVIEW"];
const HAS_RESCUER: EmergencyStatus[] = ["ASSIGNED", "ACCEPTED", "ON_THE_WAY"];
const FINISHED: EmergencyStatus[] = ["RESCUED", "UNABLE_TO_RESCUE"];

export function AdminCasePanel({ report, onChange, onReload }: { report: EmergencyDetail; onChange: (d: EmergencyDetail) => void; onReload: () => Promise<void> }) {
  const toast = useToast();
  const [dialog, setDialog] = useState<null | "assign" | "notify" | "close">(null);
  const history = useAsync(() => adminApi.assignmentHistory(report.id), [report.id, report.status, report.assigned_rescuer_id]);
  const closed = report.status === "CLOSED";

  return (
    <>
      <Card title="Admin actions" className={report.status === "UNDER_REVIEW" ? "card-alert" : "card-accent"}>
        {report.status === "UNDER_REVIEW" && (
          <p className="alert-text">⚠ No rescuer accepted this case in time. Assign a rescuer or ask nearby rescuers again.</p>
        )}
        {closed ? (
          <p className="muted">This case is closed.</p>
        ) : (
          <div className="row gap wrap">
            {NEEDS_RESCUER.includes(report.status) && (
              <>
                <button className="btn btn-primary" onClick={() => setDialog("assign")}>Assign rescuer</button>
                <button className="btn btn-secondary" onClick={() => setDialog("notify")}>Ask nearby rescuers again</button>
              </>
            )}
            {HAS_RESCUER.includes(report.status) && (
              <button className="btn btn-primary" onClick={() => setDialog("assign")}>Reassign rescuer</button>
            )}
            <button className={`btn ${FINISHED.includes(report.status) ? "btn-success" : "btn-ghost danger-text"}`} onClick={() => setDialog("close")}>
              Close case
            </button>
          </div>
        )}
      </Card>

      <Card title="Assignment history">
        <ErrorBox error={history.error} onRetry={history.reload} />
        {history.loading && !history.data ? (
          <Spinner />
        ) : history.data && history.data.length ? (
          <div className="table-wrap">
            <table className="table compact">
              <thead>
                <tr><th>Rescuer</th><th>Round</th><th>Status</th><th>Distance</th><th>Sent</th><th>Note</th></tr>
              </thead>
              <tbody>
                {history.data.map((a) => (
                  <tr key={a.id}>
                    <td>{a.rescuer_name}{a.assigned_by_admin_id ? <span className="muted small"> (admin)</span> : null}</td>
                    <td>{a.assignment_round}</td>
                    <td><Badge value={a.assignment_status} /></td>
                    <td>{formatKm(a.distance_km)}</td>
                    <td>{formatDateTime(a.notified_at)}</td>
                    <td className="truncate" title={a.rejection_reason ?? ""}>{a.rejection_reason ?? ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">No rescuers have been contacted yet.</p>
        )}
      </Card>

      {dialog === "assign" && (
        <AssignDialog
          report={report}
          reassign={HAS_RESCUER.includes(report.status)}
          onClose={() => setDialog(null)}
          onDone={async (d) => { onChange(d); toast("Rescuer assigned. They have been notified."); await history.reload(); }}
        />
      )}
      {dialog === "notify" && (
        <NotifyDialog
          report={report}
          onClose={() => setDialog(null)}
          onDone={async (msg) => { toast(msg); await Promise.all([onReload(), history.reload()]); }}
        />
      )}
      {dialog === "close" && (
        <PromptDialog
          title={`Close ${report.report_code}?`}
          message={FINISHED.includes(report.status) ? "The rescue is finished. Closing archives the case." : "This case is still open. Explain why you are closing it."}
          inputLabel="Note"
          required={!FINISHED.includes(report.status)}
          confirmText="Close case"
          danger={!FINISHED.includes(report.status)}
          onClose={() => setDialog(null)}
          onConfirm={async (note) => {
            try {
              onChange(await emergencyApi.close(report.id, note || null));
              toast("Case closed");
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </>
  );
}

function AssignDialog({ report, reassign, onClose, onDone }: { report: EmergencyDetail; reassign: boolean; onClose: () => void; onDone: (d: EmergencyDetail) => Promise<void> }) {
  const { data, error, loading, reload } = useAsync(() => adminApi.availableRescuers(report.id), [report.id]);
  const [selected, setSelected] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);

  const list = (data ?? []).filter((r) => r.user_id !== report.assigned_rescuer_id);
  const shown = showAll ? list : list.filter((r) => r.eligible);

  const submit = async () => {
    if (!selected) return setSubmitError("Choose a rescuer");
    setBusy(true);
    setSubmitError(null);
    try {
      const d = reassign ? await adminApi.reassign(report.id, selected, note.trim() || null) : await adminApi.assign(report.id, selected, note.trim() || null);
      onClose();
      await onDone(d);
    } catch (e) {
      setSubmitError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      wide
      title={reassign ? "Reassign rescuer" : "Assign a rescuer"}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" onClick={submit} disabled={busy || !selected}>{busy ? "Assigning…" : reassign ? "Reassign" : "Assign"}</button>
        </>
      }
    >
      <div className="row between mb">
        <span className="muted">Approved rescuers, nearest first. "Eligible" means available, not busy, handles {report.animal_type.toLowerCase()}s and has a recent location.</span>
        <label className="toggle"><input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} /> Show all</label>
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : shown.length === 0 ? (
        <Empty title={showAll ? "No approved rescuers" : "No eligible rescuers right now"}>
          {!showAll && <p>Tick "Show all" to assign someone who is offline or far away.</p>}
        </Empty>
      ) : (
        <div className="pick-list">
          {shown.map((r) => (
            <RescuerOption key={r.user_id} r={r} selected={selected === r.user_id} onSelect={() => setSelected(r.user_id)} />
          ))}
        </div>
      )}
      <Field label="Note to the rescuer (optional)">
        <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} />
      </Field>
      <ErrorBox error={submitError} />
    </Modal>
  );
}

function RescuerOption({ r, selected, onSelect }: { r: AvailableRescuer; selected: boolean; onSelect: () => void }) {
  return (
    <label className={`pick ${selected ? "picked" : ""}`}>
      <input type="radio" name="rescuer" checked={selected} onChange={onSelect} />
      <div className="grow">
        <div className="row between">
          <strong>{r.name}</strong>
          <span>{formatKm(r.distance_km)}</span>
        </div>
        <div className="row gap wrap small">
          {r.phone && <span className="muted">{r.phone}</span>}
          <Badge value={r.availability_status} />
          {r.busy && <span className="badge badge-warn">On a case</span>}
          {!r.supports_animal_type && <span className="badge badge-muted">Other animals</span>}
          {!r.location_fresh && <span className="badge badge-muted">Old location</span>}
          {r.eligible && <span className="badge badge-ok">Eligible</span>}
        </div>
      </div>
    </label>
  );
}

function NotifyDialog({ report, onClose, onDone }: { report: EmergencyDetail; onClose: () => void; onDone: (msg: string) => Promise<void> }) {
  const [radius, setRadius] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async () => {
    const r = radius.trim() ? Number(radius) : null;
    if (r !== null && (!Number.isFinite(r) || r <= 0 || r > 100)) return setError("Radius must be between 1 and 100 km");
    setBusy(true);
    setError(null);
    try {
      const res = await adminApi.notifyRescuers(report.id, r);
      onClose();
      await onDone(`${res.notified} rescuer${res.notified === 1 ? "" : "s"} within ${res.radius_km} km notified`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal
      title="Ask nearby rescuers again"
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" onClick={submit} disabled={busy}>{busy ? "Sending…" : "Send requests"}</button>
        </>
      }
    >
      <p className="muted mb">Sends a new request to eligible rescuers who haven't been asked about this case yet.</p>
      <Field label="Search radius in km (optional)" hint="Leave empty to use the default radius">
        <input type="number" min={1} max={100} value={radius} onChange={(e) => setRadius(e.target.value)} />
      </Field>
      <ErrorBox error={error} />
    </Modal>
  );
}
