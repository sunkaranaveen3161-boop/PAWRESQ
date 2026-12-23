import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { lostFoundApi } from "../../api/endpoints";
import type { LostFoundDetail as Detail, Match } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { MapView, STATUS_COLORS } from "../../components/MapView";
import { useToast } from "../../components/Toast";
import { Badge, Card, Empty, ErrorBox, Field, Gallery, KeyValue, Modal, PageHeader, PromptDialog, Spinner } from "../../components/ui";
import { useAsync, useInterval } from "../../hooks/useAsync";
import { formatDate, formatDateTime, formatKm, label } from "../../utils/format";

export function LostFoundDetail() {
  const id = Number(useParams().id);
  const { user } = useAuth();
  const toast = useToast();
  const { data: r, error, loading, reload, setData } = useAsync(() => lostFoundApi.get(id), [id]);
  const owner = !!r && r.user_id === user!.id;
  const matches = useAsync(() => (owner ? lostFoundApi.matches(id) : Promise.resolve([] as Match[])), [id, owner, r?.matching_status]);
  const [editing, setEditing] = useState(false);
  const [closing, setClosing] = useState(false);
  const [reuniting, setReuniting] = useState<Match | null>(null);
  useInterval(() => void reload(), r?.matching_status === "PENDING" ? 5000 : null);

  if (loading && !r) return <Spinner />;
  if (!r) return <ErrorBox error={error ?? "Post not found"} onRetry={reload} />;
  const active = r.status === "ACTIVE";

  const refresh = async () => {
    try {
      setData(await lostFoundApi.refreshMatches(r.id));
      toast("Looking for matches again…");
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };

  return (
    <>
      <PageHeader
        title={`${r.report_type === "LOST" ? "Lost" : "Found"}: ${r.animal_name || label(r.animal_type)}`}
        subtitle={<>{r.report_code} · posted by {owner ? "you" : r.reporter_name} · {formatDateTime(r.created_at)}</>}
        actions={
          <>
            <Badge value={r.report_type} />
            <Badge value={r.status} />
          </>
        }
      />
      <div className="detail-grid">
        <div className="stack">
          {owner && active && (
            <Card title="Your post" className="card-accent">
              <div className="row gap wrap">
                <button className="btn btn-secondary" onClick={() => setEditing(true)}>Edit details</button>
                <button className="btn btn-ghost" onClick={() => setClosing(true)}>Close post</button>
              </div>
            </Card>
          )}
          <Card title="Photos">
            <Gallery images={r.images} />
          </Card>
          <Card title="Details">
            <KeyValue
              items={[
                ["Animal", label(r.animal_type)],
                ["Name", r.animal_name || "—"],
                ["Breed", r.breed || "—"],
                ["Colour", r.colour || "—"],
                ["Identifying marks", r.identifying_marks || "—"],
                ["Description", r.description || "—"],
                [r.report_type === "LOST" ? "Lost on" : "Found on", formatDate(r.incident_date)],
                ["Place", r.location_description],
                ["Contact", r.contact_details ? <strong>{r.contact_details}</strong> : "—"],
                ...(r.resolved_at ? ([["Closed", formatDateTime(r.resolved_at)]] as [string, string][]) : []),
              ]}
            />
          </Card>
        </div>
        <div className="stack">
          <Card title="Location">
            <MapView points={[{ id: r.id, lat: r.latitude, lng: r.longitude, color: STATUS_COLORS[r.report_type] }]} height={240} />
          </Card>
          {owner && (
            <Card
              title="Possible matches"
              actions={r.matching_status === "FAILED" && active ? <button className="btn btn-sm btn-ghost" onClick={refresh}>Try matching again</button> : undefined}
            >
              <MatchingStatus status={r.matching_status} />
              <ErrorBox error={matches.error} onRetry={matches.reload} />
              {matches.data && matches.data.length > 0 ? (
                <div className="stack">
                  {matches.data.map((m) => (
                    <MatchRow
                      key={m.id}
                      m={m}
                      canAct={active}
                      onDismiss={async () => {
                        try {
                          await lostFoundApi.dismissMatch(m.id);
                          toast("Match dismissed");
                          await matches.reload();
                        } catch (e) {
                          toast(errorMessage(e), "error");
                        }
                      }}
                      onReunite={() => setReuniting(m)}
                    />
                  ))}
                </div>
              ) : (
                r.matching_status === "DONE" && <Empty title="No similar posts yet">We'll notify you when one is posted.</Empty>
              )}
            </Card>
          )}
          <p className="muted small"><Link to="/lost-found">← Back to Lost & Found</Link></p>
        </div>
      </div>

      {editing && <EditModal r={r} onClose={() => setEditing(false)} onSaved={(d) => { setData(d); toast("Post updated"); }} />}
      {closing && (
        <PromptDialog
          title="Close this post?"
          message={r.report_type === "LOST" ? "Close it if your pet is home, or you no longer need the post. To mark a match as your pet, use 'This is the one' on the match instead." : "Close it if the animal is back with its owner or no longer needs the post."}
          confirmText="Close post"
          onClose={() => setClosing(false)}
          onConfirm={async () => {
            try {
              setData(await lostFoundApi.resolve(r.id, "RESOLVED"));
              toast("Post closed");
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
      {reuniting && (
        <PromptDialog
          title="Reunited?"
          message={<>Confirm that <strong>{reuniting.other_report.report_code}</strong> is the same animal. Both posts are closed as reunited and the other person is notified.</>}
          confirmText="Yes, reunited 🎉"
          onClose={() => setReuniting(null)}
          onConfirm={async () => {
            try {
              setData(await lostFoundApi.resolve(r.id, "REUNITED", reuniting.id));
              toast("Wonderful! Both posts are marked as reunited.");
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </>
  );
}

function MatchingStatus({ status }: { status: Detail["matching_status"] }) {
  const text: Record<string, string> = {
    PENDING: "Comparing photos with other posts…",
    DONE: "",
    FAILED: "Photo matching didn't work for this post.",
    NOT_SUPPORTED: "Automatic photo matching is available for dogs and cats only. Browse the posts nearby instead.",
    DISABLED: "Automatic photo matching is turned off.",
  };
  return text[status] ? <p className="muted mb">{text[status]}</p> : null;
}

function MatchRow({ m, canAct, onDismiss, onReunite }: { m: Match; canAct: boolean; onDismiss: () => void; onReunite: () => void }) {
  const o = m.other_report;
  return (
    <div className="match">
      <Link to={`/lost-found/${o.id}`} className="match-thumb">
        {o.thumbnail ? <img src={o.thumbnail.url} alt="" /> : <span>🐾</span>}
      </Link>
      <div className="grow">
        <div className="row between">
          <Link to={`/lost-found/${o.id}`}><strong>{o.report_type}: {o.animal_name || label(o.animal_type)}</strong></Link>
          <span className="score" title={`Photo similarity ${Math.round(m.image_score * 100)}%`}>{Math.round(m.final_score * 100)}% similar</span>
        </div>
        <div className="muted small">{o.report_code} · {o.location_description} · {formatKm(m.distance_km)} away · {formatDate(o.incident_date)}</div>
        {m.note && <div className="muted small">{m.note}</div>}
        {canAct && o.status === "ACTIVE" && (
          <div className="row gap mt">
            <button className="btn btn-sm btn-success" onClick={onReunite}>This is the one</button>
            <button className="btn btn-sm btn-ghost" onClick={onDismiss}>Not a match</button>
          </div>
        )}
      </div>
    </div>
  );
}

function EditModal({ r, onClose, onSaved }: { r: Detail; onClose: () => void; onSaved: (d: Detail) => void }) {
  const [form, setForm] = useState({
    animal_name: r.animal_name ?? "", breed: r.breed ?? "", colour: r.colour ?? "",
    identifying_marks: r.identifying_marks ?? "", description: r.description ?? "", contact_details: r.contact_details ?? "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [k]: e.target.value });
  const save = async () => {
    setBusy(true);
    try {
      const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v.trim() || null]));
      onSaved(await lostFoundApi.update(r.id, body));
      onClose();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal title={`Edit ${r.report_code}`} onClose={onClose} footer={<><button className="btn btn-ghost" onClick={onClose}>Cancel</button><button className="btn btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save"}</button></>}>
      <div className="stack">
        <div className="grid-2">
          <Field label="Name"><input value={form.animal_name} onChange={set("animal_name")} maxLength={100} /></Field>
          <Field label="Breed"><input value={form.breed} onChange={set("breed")} maxLength={100} /></Field>
        </div>
        <Field label="Colour"><input value={form.colour} onChange={set("colour")} maxLength={100} /></Field>
        <Field label="Identifying marks"><input value={form.identifying_marks} onChange={set("identifying_marks")} maxLength={500} /></Field>
        <Field label="Description"><textarea rows={3} value={form.description} onChange={set("description")} maxLength={2000} /></Field>
        <Field label="Contact details"><input value={form.contact_details} onChange={set("contact_details")} maxLength={255} /></Field>
        <ErrorBox error={error} />
      </div>
    </Modal>
  );
}
