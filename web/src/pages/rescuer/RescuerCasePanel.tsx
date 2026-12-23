// Rescuer actions on a case: accept / decline a request, then on the way -> rescued / unable, or give it up.
import { useState } from "react";
import { ApiError, errorMessage } from "../../api/client";
import { rescuerApi } from "../../api/endpoints";
import type { EmergencyDetail, RescuerAssignment } from "../../api/types";
import { uploadFiles } from "../../api/upload";
import { FilePicker } from "../../components/FilePicker";
import { useToast } from "../../components/Toast";
import { Card, ErrorBox, Field, Modal, PromptDialog, Spinner } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { directionsUrl, formatKm, label } from "../../utils/format";

const OPEN = ["PENDING", "NOTIFIED", "ACCEPTED"];

export function RescuerCasePanel({ report, onChange, onReload }: { report: EmergencyDetail; onChange: (d: EmergencyDetail) => void; onReload: () => Promise<void> }) {
  const toast = useToast();
  const { data, loading, reload } = useAsync(() => rescuerApi.assignments({ page_size: 100 }), [report.id, report.status]);
  const [dialog, setDialog] = useState<null | "reject" | "cancel" | "unable" | "rescued">(null);
  const [busy, setBusy] = useState(false);

  if (loading && !data) return <Card title="Your assignment"><Spinner /></Card>;
  const mine = (data?.items ?? []).filter((a) => a.emergency_report_id === report.id);
  const assignment: RescuerAssignment | undefined = mine.find((a) => OPEN.includes(a.assignment_status)) ?? mine[0];
  if (!assignment) return null;

  const refresh = async () => {
    await Promise.all([reload(), onReload()]);
  };
  const run = async (fn: () => Promise<EmergencyDetail | unknown>, ok: string) => {
    setBusy(true);
    try {
      const r = await fn();
      if (r && typeof r === "object" && "report_code" in r) onChange(r as EmergencyDetail);
      toast(ok);
      await refresh();
    } catch (e) {
      toast(e instanceof ApiError && e.code === "case_already_taken" ? "Another rescuer has already taken this case." : errorMessage(e), "error");
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  const s = assignment.assignment_status;
  const isRequest = s === "NOTIFIED" || s === "PENDING";
  const active = s === "ACCEPTED" && report.assigned_rescuer_id === assignment.rescuer_id;

  return (
    <Card title="Your assignment" className="card-accent">
      <p className="muted">
        {s === "PENDING" && "An admin assigned this case to you. Please confirm or decline."}
        {s === "NOTIFIED" && "You were asked to help with this case. The first rescuer to accept takes it."}
        {s === "ACCEPTED" && report.status === "ACCEPTED" && "You accepted this case. Head out when you're ready."}
        {s === "ACCEPTED" && report.status === "ON_THE_WAY" && "You're on the way. Update the case when you reach the animal."}
        {!isRequest && !active && `This request is ${label(s).toLowerCase()}.`}
        {assignment.distance_km !== null && ` · ${formatKm(assignment.distance_km)} away`}
      </p>

      {isRequest && (
        <div className="row gap mt">
          <button className="btn btn-primary" disabled={busy} onClick={() => run(() => rescuerApi.accept(assignment.id), "Case accepted. The reporter has been told you're coming.")}>
            ✓ Accept case
          </button>
          <button className="btn btn-ghost" disabled={busy} onClick={() => setDialog("reject")}>Decline</button>
        </div>
      )}

      {active && (
        <div className="row gap mt wrap">
          {report.status === "ACCEPTED" && (
            <button className="btn btn-primary" disabled={busy} onClick={() => run(() => rescuerApi.updateStatus(report.id, { status: "ON_THE_WAY" }), "Marked as on the way")}>
              🚗 I'm on the way
            </button>
          )}
          {report.status === "ON_THE_WAY" && (
            <button className="btn btn-success" disabled={busy} onClick={() => setDialog("rescued")}>✓ Mark rescued</button>
          )}
          <button className="btn btn-secondary" disabled={busy} onClick={() => setDialog("unable")}>Unable to rescue</button>
          <a className="btn btn-ghost" href={directionsUrl(report.latitude, report.longitude)} target="_blank" rel="noreferrer">Directions ↗</a>
          <button className="btn btn-ghost danger-text" disabled={busy} onClick={() => setDialog("cancel")}>Give up case</button>
        </div>
      )}

      {dialog === "reject" && (
        <PromptDialog
          title="Decline this request?"
          inputLabel="Reason"
          required
          confirmText="Decline"
          onClose={() => setDialog(null)}
          onConfirm={async (reason) => run(() => rescuerApi.reject(assignment.id, reason), "Request declined")}
        />
      )}
      {dialog === "cancel" && (
        <PromptDialog
          title="Give up this case?"
          message="The case goes back to other nearby rescuers. Use this only if you really can't continue."
          inputLabel="Reason"
          required
          danger
          confirmText="Give up case"
          onClose={() => setDialog(null)}
          onConfirm={async (reason) => run(() => rescuerApi.cancel(assignment.id, reason), "Case handed back")}
        />
      )}
      {dialog === "unable" && (
        <PromptDialog
          title="Unable to rescue"
          message="Explain what happened. The reporter and the admins will see this note."
          inputLabel="What happened"
          required
          confirmText="Submit"
          onClose={() => setDialog(null)}
          onConfirm={async (note) => run(() => rescuerApi.updateStatus(report.id, { status: "UNABLE_TO_RESCUE", note }), "Case updated")}
        />
      )}
      {dialog === "rescued" && <RescuedDialog report={report} onClose={() => setDialog(null)} onDone={async (d) => { onChange(d); toast("Marked as rescued. Thank you!"); await refresh(); }} />}
    </Card>
  );
}

function RescuedDialog({ report, onClose, onDone }: { report: EmergencyDetail; onClose: () => void; onDone: (d: EmergencyDetail) => Promise<void> }) {
  const [note, setNote] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const submit = async () => {
    setError(null);
    try {
      let ids: number[] = [];
      if (files.length) {
        setBusy("Uploading photos…");
        ids = await uploadFiles(files, "RESCUE_COMPLETION_IMAGE");
      }
      setBusy("Saving…");
      const d = await rescuerApi.updateStatus(report.id, { status: "RESCUED", note: note.trim() || null, completion_image_ids: ids });
      onClose();
      await onDone(d);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };
  return (
    <Modal
      title="Mark as rescued"
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-success" onClick={submit} disabled={!!busy}>{busy ?? "Mark rescued"}</button>
        </>
      }
    >
      <div className="stack">
        <Field label="Note (optional)" hint="e.g. Taken to the city vet hospital">
          <textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} />
        </Field>
        <Field label="Completion photos (optional)">
          <FilePicker files={files} onChange={setFiles} purpose="RESCUE_COMPLETION_IMAGE" max={5} label="Add photo" />
        </Field>
        <ErrorBox error={error} />
      </div>
    </Modal>
  );
}
