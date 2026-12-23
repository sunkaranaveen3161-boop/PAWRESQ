// One case page for everyone: reporter, rescuer and admin see the same details with their own actions.
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { emergencyApi } from "../../api/endpoints";
import type { EmergencyDetail as Detail, EmergencyStatus } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { MapView, STATUS_COLORS } from "../../components/MapView";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErrorBox, Field, Gallery, KeyValue, Modal, PageHeader, PromptDialog, Select, Spinner } from "../../components/ui";
import { useAsync, useInterval } from "../../hooks/useAsync";
import { EMERGENCY_TYPES, type EmergencyType } from "../../api/types";
import { EMERGENCY_STATUS_LABEL, directionsUrl, formatDateTime, label, timeAgo } from "../../utils/format";
import { AdminCasePanel } from "../admin/AdminCasePanel";
import { RescuerCasePanel } from "../rescuer/RescuerCasePanel";
import { phoneProblem } from "../auth/AuthShell";

const UNASSIGNED: EmergencyStatus[] = ["SUBMITTED", "AWAITING_RESCUER", "UNDER_REVIEW"];

export function EmergencyDetail() {
  const id = Number(useParams().id);
  const { user } = useAuth();
  const { data: report, error, loading, reload, setData } = useAsync(() => emergencyApi.get(id), [id]);
  // Keep the case fresh while it is open (status changes, AI description, rescuer updates).
  useInterval(() => void reload(), report && report.status !== "CLOSED" ? 15_000 : null);

  if (loading && !report) return <Spinner />;
  if (!report) return <ErrorBox error={error ?? "Report not found"} onRetry={reload} />;

  const isReporter = report.reporter.id === user!.id;
  const evidence = report.images.filter((i) => i.purpose !== "RESCUE_COMPLETION_IMAGE");
  const completion = report.images.filter((i) => i.purpose === "RESCUE_COMPLETION_IMAGE");
  const update = (d: Detail) => setData(d);

  return (
    <>
      <PageHeader
        title={`Case ${report.report_code}`}
        subtitle={
          <>
            {label(report.animal_type)} · {label(report.emergency_type)} · reported {timeAgo(report.created_at)}
          </>
        }
        actions={<Badge value={report.status} text={EMERGENCY_STATUS_LABEL[report.status]} />}
      />
      <ErrorBox error={error} />
      <StatusSteps status={report.status} />

      <div className="detail-grid">
        <div className="stack">
          {isReporter && UNASSIGNED.includes(report.status) && <ReporterActions report={report} onChange={update} />}
          {user!.role === "RESCUER" && !isReporter && <RescuerCasePanel report={report} onChange={update} onReload={reload} />}
          {user!.role === "ADMIN" && <AdminCasePanel report={report} onChange={update} onReload={reload} />}

          <Card title="Details">
            <KeyValue
              items={[
                ["Animal", label(report.animal_type)],
                ["Situation", label(report.emergency_type)],
                ["Description", report.description || <span className="muted">No description</span>],
                ["Address", report.address],
                ["Reported by", `${report.reporter.name}${report.reporter.phone ? ` · ${report.reporter.phone}` : ""}`],
                ["Contact phone", report.contact_phone ? <a href={`tel:${report.contact_phone}`}>{report.contact_phone}</a> : <span className="muted">Hidden or not given</span>],
                [
                  "Rescuer",
                  report.assigned_rescuer ? (
                    <>
                      {report.assigned_rescuer.name}
                      {report.assigned_rescuer.phone && (
                        <> · <a href={`tel:${report.assigned_rescuer.phone}`}>{report.assigned_rescuer.phone}</a></>
                      )}
                    </>
                  ) : (
                    <span className="muted">Not assigned yet</span>
                  ),
                ],
                ["Reported at", formatDateTime(report.created_at)],
                ...(report.closed_at ? ([["Closed at", formatDateTime(report.closed_at)]] as [string, string][]) : []),
              ]}
            />
          </Card>

          <Card title="Photos">
            <Gallery images={evidence} />
            {completion.length > 0 && (
              <>
                <h3 className="mt">Rescue completion photos</h3>
                <Gallery images={completion} />
              </>
            )}
          </Card>

          <AiDescription report={report} />
        </div>

        <div className="stack">
          <Card
            title="Location"
            actions={
              <a className="btn btn-sm btn-ghost" href={directionsUrl(report.latitude, report.longitude)} target="_blank" rel="noreferrer">
                Directions ↗
              </a>
            }
          >
            <MapView points={[{ id: report.id, lat: report.latitude, lng: report.longitude, color: STATUS_COLORS[report.status] }]} height={260} />
            <p className="muted small mt">{report.latitude.toFixed(5)}, {report.longitude.toFixed(5)}</p>
          </Card>
          <Card title="Timeline">
            <ol className="timeline">
              {[...report.history].reverse().map((h, i) => (
                <li key={i}>
                  <span className="tl-dot" style={{ background: STATUS_COLORS[h.to_status] }} />
                  <div>
                    <strong>{EMERGENCY_STATUS_LABEL[h.to_status]}</strong>
                    <span className="muted small"> · {formatDateTime(h.created_at)}</span>
                    {h.note && <p className="tl-note">{h.note}</p>}
                  </div>
                </li>
              ))}
            </ol>
          </Card>
          {user!.role !== "ADMIN" && (
            <p className="muted small">
              <Link to={user!.role === "RESCUER" && !isReporter ? "/rescuer" : "/emergencies"}>← Back</Link>
            </p>
          )}
        </div>
      </div>
    </>
  );
}

const FLOW: EmergencyStatus[] = ["AWAITING_RESCUER", "ACCEPTED", "ON_THE_WAY", "RESCUED", "CLOSED"];

function StatusSteps({ status }: { status: EmergencyStatus }) {
  const map: Partial<Record<EmergencyStatus, number>> = {
    SUBMITTED: 0, AWAITING_RESCUER: 0, UNDER_REVIEW: 0, ASSIGNED: 1, ACCEPTED: 1, ON_THE_WAY: 2,
    RESCUED: 3, UNABLE_TO_RESCUE: 3, CLOSED: 4,
  };
  const at = map[status] ?? 0;
  const names = ["Finding rescuer", "Rescuer accepted", "On the way", status === "UNABLE_TO_RESCUE" ? "Couldn't rescue" : "Rescued", "Closed"];
  return (
    <ol className="steps" aria-label="Progress">
      {FLOW.map((s, i) => (
        <li key={s} className={i < at ? "done" : i === at ? "current" : ""}>
          <span className="step-dot">{i < at ? "✓" : i + 1}</span>
          <span className="step-text">{names[i]}</span>
        </li>
      ))}
    </ol>
  );
}

function AiDescription({ report }: { report: Detail }) {
  const s = report.ai_description_status;
  if (s === "DISABLED" || s === "FAILED") return null;
  return (
    <Card title={<>AI photo description <span className="badge badge-muted">Trial</span></>}>
      {s === "PENDING" ? (
        <p className="muted">Describing the photo… this usually takes a few seconds.</p>
      ) : (
        <>
          <p>{report.ai_description}</p>
          <p className="muted small">
            {s === "UNCLEAR" ? "The photo was unclear. " : ""}Generated automatically from the first photo. It may be inaccurate
            and is not a diagnosis.
          </p>
        </>
      )}
    </Card>
  );
}

function ReporterActions({ report, onChange }: { report: Detail; onChange: (d: Detail) => void }) {
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  return (
    <Card title="Your report" className="card-accent">
      <p className="muted">You can change or withdraw this report until a rescuer takes the case.</p>
      <div className="row gap mt">
        <button className="btn btn-secondary" onClick={() => setEditing(true)}>Edit report</button>
        <button className="btn btn-ghost danger-text" onClick={() => setWithdrawing(true)}>Withdraw report</button>
      </div>
      {editing && <EditReportModal report={report} onClose={() => setEditing(false)} onSaved={(d) => { onChange(d); toast("Report updated"); }} />}
      {withdrawing && (
        <PromptDialog
          title="Withdraw this report?"
          message="Rescuers will no longer be asked to help with this case."
          inputLabel="Reason"
          confirmText="Withdraw"
          danger
          onClose={() => setWithdrawing(false)}
          onConfirm={async (note) => {
            try {
              onChange(await emergencyApi.close(report.id, note || "Withdrawn by reporter"));
              toast("Report withdrawn");
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </Card>
  );
}

function EditReportModal({ report, onClose, onSaved }: { report: Detail; onClose: () => void; onSaved: (d: Detail) => void }) {
  const [type, setType] = useState<EmergencyType | "">(report.emergency_type);
  const [description, setDescription] = useState(report.description ?? "");
  const [address, setAddress] = useState(report.address);
  const [phone, setPhone] = useState(report.contact_phone ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const save = async () => {
    const pp = phoneProblem(phone);
    if (pp) return setError(pp);
    if (address.trim().length < 3) return setError("Address is too short");
    setBusy(true);
    try {
      onSaved(await emergencyApi.update(report.id, {
        emergency_type: type || undefined,
        description: description.trim() || null,
        address: address.trim(),
        contact_phone: phone.trim() || null,
      }));
      onClose();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal
      title={`Edit ${report.report_code}`}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save"}</button>
        </>
      }
    >
      <div className="stack">
        <Field label="Situation">
          <Select value={type} onChange={setType} options={EMERGENCY_TYPES} />
        </Field>
        <Field label="Description">
          <textarea rows={4} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />
        </Field>
        <Field label="Address / landmark">
          <input value={address} onChange={(e) => setAddress(e.target.value)} maxLength={255} />
        </Field>
        <Field label="Contact phone">
          <input type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
        </Field>
        <ErrorBox error={error} />
      </div>
    </Modal>
  );
}

