import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { animalsApi, uploadsApi } from "../../api/endpoints";
import {
  DOCUMENT_TYPES, HEALTH_RECORD_TYPES, REMINDER_TYPES,
  type AnimalDetail as Animal, type AnimalFile, type DocumentType, type HealthRecord, type HealthRecordType, type Reminder, type ReminderType,
} from "../../api/types";
import { uploadFiles } from "../../api/upload";
import { FilePicker } from "../../components/FilePicker";
import { useToast } from "../../components/Toast";
import { Badge, Card, Empty, ErrorBox, Field, Gallery, KeyValue, Modal, PageHeader, Pagination, PromptDialog, Select, Spinner, Tabs } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { formatBytes, formatDate, formatDateTime, label, todayIso } from "../../utils/format";

type Tab = "records" | "files" | "reminders";

export function AnimalDetail() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") as Tab) || "records";
  const { data: a, error, loading, reload } = useAsync(() => animalsApi.get(id), [id]);
  const [deleting, setDeleting] = useState(false);

  if (loading && !a) return <Spinner />;
  if (!a) return <ErrorBox error={error ?? "Animal not found"} onRetry={reload} />;

  return (
    <>
      <PageHeader
        title={a.animal_name}
        subtitle={<>{a.animal_code} · {label(a.animal_type)}{a.breed ? ` · ${a.breed}` : ""}</>}
        actions={
          <>
            <Link to={`/animals/${a.id}/edit`} className="btn btn-secondary">Edit profile</Link>
            <button className="btn btn-ghost danger-text" onClick={() => setDeleting(true)}>Delete</button>
          </>
        }
      />
      <div className="animal-head card">
        <div className="animal-photo">{a.profile_photo ? <img src={a.profile_photo.url} alt="" /> : <span>🐾</span>}</div>
        <KeyValue
          items={[
            ["Gender", label(a.gender)],
            ["Born", a.date_of_birth ? formatDate(a.date_of_birth) : a.estimated_age ? `About ${a.estimated_age}` : "—"],
            ["Colour", a.colour || "—"],
            ["Identifying marks", a.identifying_marks || "—"],
            ["Notes", a.general_notes || "—"],
            ["Next reminder", a.next_reminder ? `${a.next_reminder.title} · ${formatDate(a.next_reminder.due_date)}` : "None"],
          ]}
        />
      </div>

      <Tabs<Tab>
        tabs={[
          { id: "records", text: "Health records", count: a.health_record_count },
          { id: "files", text: "Photos & documents", count: a.photo_count + a.document_count },
          { id: "reminders", text: "Reminders" },
        ]}
        active={tab}
        onChange={(t) => setParams({ tab: t })}
      />
      {tab === "records" && <Records animal={a} onChange={reload} />}
      {tab === "files" && <Files animal={a} onChange={reload} />}
      {tab === "reminders" && <Reminders animal={a} onChange={reload} />}

      {deleting && (
        <PromptDialog
          title={`Delete ${a.animal_name}?`}
          message="This permanently deletes the profile, all health records, reminders, photos and documents."
          confirmText="Delete everything"
          danger
          onClose={() => setDeleting(false)}
          onConfirm={async () => {
            try {
              await animalsApi.remove(a.id);
              toast(`${a.animal_name} deleted`);
              navigate("/animals", { replace: true });
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </>
  );
}

// ----------------------------------------------------------------------------- health records

function Records({ animal, onChange }: { animal: Animal; onChange: () => Promise<void> }) {
  const toast = useToast();
  const [type, setType] = useState<HealthRecordType | "">("");
  const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useAsync(() => animalsApi.records(animal.id, { record_type: type, page, page_size: 10 }), [animal.id, type, page]);
  const [editing, setEditing] = useState<HealthRecord | "new" | null>(null);
  const [deleting, setDeleting] = useState<HealthRecord | null>(null);
  const [attachTo, setAttachTo] = useState<HealthRecord | null>(null);
  const changed = async () => {
    await Promise.all([reload(), onChange()]);
  };

  return (
    <>
      <div className="filters">
        <Select value={type} onChange={(v) => { setType(v); setPage(1); }} options={HEALTH_RECORD_TYPES} placeholder="All record types" />
        <div className="grow" />
        <button className="btn btn-primary" onClick={() => setEditing("new")}>＋ Add record</button>
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : !data || data.items.length === 0 ? (
        <Empty title="No health records yet">Add vaccinations, deworming, vet visits and treatments.</Empty>
      ) : (
        <div className="stack">
          {data.items.map((r) => (
            <div key={r.id} className="record">
              <div className="record-date">
                <strong>{formatDate(r.record_date)}</strong>
                <Badge value={r.record_type} text={label(r.record_type)} />
              </div>
              <div className="grow">
                <div className="row between">
                  <strong>{r.title}</strong>
                  <div className="row gap">
                    <button className="btn btn-sm btn-ghost" onClick={() => setAttachTo(r)}>Attach document</button>
                    <button className="btn btn-sm btn-ghost" onClick={() => setEditing(r)}>Edit</button>
                    <button className="btn btn-sm btn-ghost danger-text" onClick={() => setDeleting(r)}>Delete</button>
                  </div>
                </div>
                {r.description && <p className="pre">{r.description}</p>}
                {r.next_reminder_date && (
                  <p className="small">⏰ Next due {formatDate(r.next_reminder_date)}{r.reminder ? ` · reminder ${label(r.reminder.status).toLowerCase()}` : ""}</p>
                )}
                {r.documents.length > 0 && <DocList files={r.documents} />}
              </div>
            </div>
          ))}
          <p className="muted small">Health records are entered by you. They are not veterinary records.</p>
        </div>
      )}
      {data && <Pagination page={page} pageSize={10} total={data.total} onPage={setPage} />}
      {editing && (
        <RecordModal
          animal={animal}
          record={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={async () => { toast("Record saved"); await changed(); }}
        />
      )}
      {attachTo && (
        <UploadModal
          animal={animal}
          record={attachTo}
          onClose={() => setAttachTo(null)}
          onDone={async () => { toast("Document attached"); await changed(); }}
        />
      )}
      {deleting && (
        <PromptDialog
          title="Delete this record?"
          message={`"${deleting.title}" and its reminder will be deleted. Attached documents stay in Photos & documents.`}
          confirmText="Delete"
          danger
          onClose={() => setDeleting(null)}
          onConfirm={async () => {
            try {
              await animalsApi.deleteRecord(deleting.id);
              toast("Record deleted");
              await changed();
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </>
  );
}

function RecordModal({ animal, record, onClose, onSaved }: { animal: Animal; record: HealthRecord | null; onClose: () => void; onSaved: () => Promise<void> }) {
  const [type, setType] = useState<HealthRecordType | "">(record?.record_type ?? "VACCINATION");
  const [title, setTitle] = useState(record?.title ?? "");
  const [description, setDescription] = useState(record?.description ?? "");
  const [date, setDate] = useState(record?.record_date ?? todayIso());
  const [next, setNext] = useState(record?.next_reminder_date ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    if (!title.trim()) return setError("Enter a title");
    if (!date) return setError("Choose the record date");
    if (next && next < date) return setError("The next due date must be after the record date");
    setBusy(true);
    setError(null);
    try {
      const body = { record_type: type, title: title.trim(), description: description.trim() || null, record_date: date, next_reminder_date: next || null };
      if (record) await animalsApi.updateRecord(record.id, body);
      else await animalsApi.createRecord(animal.id, body);
      onClose();
      await onSaved();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={record ? "Edit health record" : `New health record for ${animal.animal_name}`} onClose={onClose} footer={<><button className="btn btn-ghost" onClick={onClose}>Cancel</button><button className="btn btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save"}</button></>}>
      <div className="stack">
        <div className="grid-2">
          <Field label="Type"><Select value={type} onChange={setType} options={HEALTH_RECORD_TYPES} /></Field>
          <Field label="Date"><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
        </div>
        <Field label="Title"><input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} placeholder="e.g. Rabies vaccine" autoFocus /></Field>
        <Field label="Details (optional)"><textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={5000} placeholder="Vet, clinic, notes" /></Field>
        <Field label="Next due date (optional)" hint="A reminder is created automatically for a date from today onwards">
          <input type="date" value={next} min={date || undefined} onChange={(e) => setNext(e.target.value)} />
        </Field>
        <ErrorBox error={error} />
      </div>
    </Modal>
  );
}

// ----------------------------------------------------------------------------- files

function DocList({ files, onDelete }: { files: AnimalFile[]; onDelete?: (f: AnimalFile) => void }) {
  return (
    <ul className="doc-list">
      {files.map((f) => (
        <li key={f.upload_id}>
          <a href={f.url} target="_blank" rel="noreferrer">📄 {f.filename}</a>
          <span className="muted small">{f.document_type ? label(f.document_type) : label(f.purpose)} · {formatBytes(f.file_size)} · {formatDateTime(f.created_at)}</span>
          {onDelete && <button className="btn btn-sm btn-ghost danger-text" onClick={() => onDelete(f)}>Delete</button>}
        </li>
      ))}
    </ul>
  );
}

function Files({ animal, onChange }: { animal: Animal; onChange: () => Promise<void> }) {
  const toast = useToast();
  const { data, error, loading, reload } = useAsync(() => animalsApi.files(animal.id), [animal.id]);
  const [uploading, setUploading] = useState(false);
  const [deleting, setDeleting] = useState<AnimalFile | null>(null);
  const photos = (data ?? []).filter((f) => f.purpose === "ANIMAL_PHOTO");
  const docs = (data ?? []).filter((f) => f.purpose === "ANIMAL_DOCUMENT");
  const changed = async () => {
    await Promise.all([reload(), onChange()]);
  };
  const setProfile = async (f: AnimalFile) => {
    try {
      await animalsApi.update(animal.id, { profile_photo_upload_id: f.upload_id });
      toast("Profile photo updated");
      await onChange();
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };

  return (
    <>
      <div className="filters">
        <div className="grow" />
        <button className="btn btn-primary" onClick={() => setUploading(true)}>＋ Upload</button>
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : (
        <div className="grid-2 align-start">
          <Card title={`Photos (${photos.length})`}>
            <Gallery images={photos} empty="No photos yet" />
            {photos.length > 0 && (
              <div className="row gap wrap mt small">
                {photos.map((p, i) => (
                  <span key={p.upload_id} className="row gap">
                    Photo {i + 1}:
                    {animal.profile_photo?.upload_id === p.upload_id ? <Badge value="ACTIVE" text="Profile photo" /> : <button className="btn btn-sm btn-ghost" onClick={() => setProfile(p)}>Make profile photo</button>}
                    <button className="btn btn-sm btn-ghost danger-text" onClick={() => setDeleting(p)}>Delete</button>
                  </span>
                ))}
              </div>
            )}
          </Card>
          <Card title={`Documents (${docs.length})`}>
            {docs.length ? <DocList files={docs} onDelete={setDeleting} /> : <p className="muted">No documents yet. Upload vaccination certificates, prescriptions or reports.</p>}
          </Card>
        </div>
      )}
      {uploading && <UploadModal animal={animal} onClose={() => setUploading(false)} onDone={async () => { toast("Uploaded"); await changed(); }} />}
      {deleting && (
        <PromptDialog
          title={`Delete ${deleting.filename}?`}
          confirmText="Delete"
          danger
          onClose={() => setDeleting(null)}
          onConfirm={async () => {
            try {
              await uploadsApi.remove(deleting.upload_id);
              toast("File deleted");
              await changed();
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </>
  );
}

function UploadModal({ animal, record, onClose, onDone }: { animal: Animal; record?: HealthRecord; onClose: () => void; onDone: () => Promise<void> }) {
  const [kind, setKind] = useState<"ANIMAL_DOCUMENT" | "ANIMAL_PHOTO">("ANIMAL_DOCUMENT");
  const [docType, setDocType] = useState<DocumentType | "">(record?.record_type === "VACCINATION" ? "VACCINATION_CERTIFICATE" : "OTHER");
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const purpose = record ? "ANIMAL_DOCUMENT" : kind;

  const submit = async () => {
    if (!files.length) return setError("Choose at least one file");
    setError(null);
    try {
      setBusy("Uploading…");
      const ids = await uploadFiles(files, purpose, purpose === "ANIMAL_DOCUMENT" ? (docType || "OTHER") : null);
      setBusy("Attaching…");
      await animalsApi.attachFiles(animal.id, ids, record?.id ?? null);
      onClose();
      await onDone();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <Modal title={record ? `Attach a document to "${record.title}"` : `Upload for ${animal.animal_name}`} onClose={onClose} footer={<><button className="btn btn-ghost" onClick={onClose}>Cancel</button><button className="btn btn-primary" onClick={submit} disabled={!!busy}>{busy ?? "Upload"}</button></>}>
      <div className="stack">
        {!record && (
          <Field label="What are you uploading?">
            <select value={kind} onChange={(e) => { setKind(e.target.value as typeof kind); setFiles([]); }}>
              <option value="ANIMAL_DOCUMENT">Documents (certificates, prescriptions, reports)</option>
              <option value="ANIMAL_PHOTO">Photos</option>
            </select>
          </Field>
        )}
        {purpose === "ANIMAL_DOCUMENT" && (
          <Field label="Document type">
            <Select value={docType} onChange={setDocType} options={DOCUMENT_TYPES} />
          </Field>
        )}
        <FilePicker files={files} onChange={setFiles} purpose={purpose} max={5} label="Choose files" />
        <ErrorBox error={error} />
      </div>
    </Modal>
  );
}

// ----------------------------------------------------------------------------- reminders

function Reminders({ animal, onChange }: { animal: Animal; onChange: () => Promise<void> }) {
  const toast = useToast();
  const [status, setStatus] = useState<"" | "SCHEDULED" | "SENT" | "DONE">("");
  const { data, error, loading, reload } = useAsync(() => animalsApi.reminders(animal.id, status || undefined), [animal.id, status]);
  const [editing, setEditing] = useState<Reminder | "new" | null>(null);
  const [deleting, setDeleting] = useState<Reminder | null>(null);
  const changed = async () => {
    await Promise.all([reload(), onChange()]);
  };
  const done = async (r: Reminder) => {
    try {
      await animalsApi.reminderDone(r.id);
      toast("Marked as done");
      await changed();
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };

  return (
    <>
      <div className="filters">
        <Select value={status} onChange={setStatus} options={["SCHEDULED", "SENT", "DONE"] as const} placeholder="All reminders" />
        <div className="grow" />
        <button className="btn btn-primary" onClick={() => setEditing("new")}>＋ Add reminder</button>
      </div>
      <p className="muted small mb">Reminders arrive as PAWRESQ notifications at 9 am, the chosen number of days before the due date.</p>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : !data || data.length === 0 ? (
        <Empty title="No reminders" />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Due</th><th>Reminder</th><th>Type</th><th>Notify</th><th>Status</th><th /></tr></thead>
            <tbody>
              {data.map((r) => (
                <tr key={r.id}>
                  <td className="nowrap"><strong>{formatDate(r.due_date)}</strong></td>
                  <td>
                    {r.title}
                    {r.notes && <div className="muted small">{r.notes}</div>}
                    {r.health_record_id && <div className="muted small">From a health record</div>}
                  </td>
                  <td>{label(r.reminder_type)}</td>
                  <td className="nowrap">{r.remind_days_before === 0 ? "On the day" : `${r.remind_days_before} day${r.remind_days_before > 1 ? "s" : ""} before`}</td>
                  <td><Badge value={r.status} /></td>
                  <td className="nowrap">
                    {r.status !== "DONE" && <button className="btn btn-sm btn-success" onClick={() => done(r)}>Done</button>}{" "}
                    {!r.health_record_id && r.status !== "DONE" && <button className="btn btn-sm btn-ghost" onClick={() => setEditing(r)}>Edit</button>}{" "}
                    {!r.health_record_id && <button className="btn btn-sm btn-ghost danger-text" onClick={() => setDeleting(r)}>Delete</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && <ReminderModal animal={animal} reminder={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSaved={async () => { toast("Reminder saved"); await changed(); }} />}
      {deleting && (
        <PromptDialog
          title="Delete this reminder?"
          confirmText="Delete"
          danger
          onClose={() => setDeleting(null)}
          onConfirm={async () => {
            try {
              await animalsApi.deleteReminder(deleting.id);
              toast("Reminder deleted");
              await changed();
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </>
  );
}

function ReminderModal({ animal, reminder, onClose, onSaved }: { animal: Animal; reminder: Reminder | null; onClose: () => void; onSaved: () => Promise<void> }) {
  const [type, setType] = useState<ReminderType | "">(reminder?.reminder_type ?? "VACCINATION");
  const [title, setTitle] = useState(reminder?.title ?? "");
  const [notes, setNotes] = useState(reminder?.notes ?? "");
  const [due, setDue] = useState(reminder?.due_date ?? "");
  const [days, setDays] = useState(String(reminder?.remind_days_before ?? 1));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    const d = Number(days);
    if (!title.trim()) return setError("Enter a title");
    if (!due) return setError("Choose the due date");
    if (!reminder && due < todayIso()) return setError("The due date can't be in the past");
    if (!Number.isInteger(d) || d < 0 || d > 30) return setError("Notify between 0 and 30 days before");
    setBusy(true);
    setError(null);
    try {
      if (reminder) await animalsApi.updateReminder(reminder.id, { title: title.trim(), notes: notes.trim() || null, due_date: due, remind_days_before: d });
      else await animalsApi.createReminder(animal.id, { reminder_type: type, title: title.trim(), notes: notes.trim() || null, due_date: due, remind_days_before: d });
      onClose();
      await onSaved();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={reminder ? "Edit reminder" : `New reminder for ${animal.animal_name}`} onClose={onClose} footer={<><button className="btn btn-ghost" onClick={onClose}>Cancel</button><button className="btn btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save"}</button></>}>
      <div className="stack">
        {!reminder && <Field label="Type"><Select value={type} onChange={setType} options={REMINDER_TYPES} /></Field>}
        <Field label="Title"><input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} placeholder="e.g. Annual booster" autoFocus /></Field>
        <div className="grid-2">
          <Field label="Due date"><input type="date" value={due} min={todayIso()} onChange={(e) => setDue(e.target.value)} /></Field>
          <Field label="Notify me (days before)"><input type="number" min={0} max={30} value={days} onChange={(e) => setDays(e.target.value)} /></Field>
        </div>
        <Field label="Notes (optional)"><textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} /></Field>
        <ErrorBox error={error} />
      </div>
    </Modal>
  );
}
