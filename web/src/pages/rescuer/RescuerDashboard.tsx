import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, errorMessage } from "../../api/client";
import { rescuerApi } from "../../api/endpoints";
import type { RescuerAssignment } from "../../api/types";
import { MapView, STATUS_COLORS } from "../../components/MapView";
import { useToast } from "../../components/Toast";
import { Badge, Card, Empty, ErrorBox, PageHeader, Pagination, PromptDialog, Spinner, StatCard, Tabs } from "../../components/ui";
import { useAsync, useInterval } from "../../hooks/useAsync";
import { getPosition } from "../../hooks/useGeolocation";
import { EMERGENCY_STATUS_LABEL, formatDateTime, formatKm, label, timeAgo } from "../../utils/format";

type Tab = "requests" | "active" | "history";
const PAGE_SIZE = 10;

export function RescuerDashboard() {
  const toast = useToast();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") as Tab) || "requests";
  const [page, setPage] = useState(1);
  const profile = useAsync(() => rescuerApi.profile(), []);
  const notified = useAsync(() => rescuerApi.assignments({ status: "NOTIFIED", page_size: 50 }), []);
  const pending = useAsync(() => rescuerApi.assignments({ status: "PENDING", page_size: 50 }), []);
  const accepted = useAsync(() => rescuerApi.assignments({ status: "ACCEPTED", page_size: 10 }), []);
  const history = useAsync(() => rescuerApi.assignments({ page, page_size: PAGE_SIZE }), [page]);
  const [busy, setBusy] = useState(false);
  const [rejecting, setRejecting] = useState<RescuerAssignment | null>(null);

  const reloadAll = () => Promise.all([notified.reload(), pending.reload(), accepted.reload(), history.reload()]);
  useInterval(() => void reloadAll(), 20_000);

  const p = profile.data;
  const approved = p?.approval_status === "APPROVED";
  const available = p?.availability_status === "AVAILABLE";
  const requests = [...(pending.data?.items ?? []), ...(notified.data?.items ?? [])];
  const active = accepted.data?.items ?? [];

  const toggle = async () => {
    if (!p) return;
    setBusy(true);
    try {
      if (!available) {
        // Share a fresh location first so nearby requests can reach this rescuer.
        try {
          const pos = await getPosition();
          await rescuerApi.setLocation(pos.latitude, pos.longitude);
        } catch (e) {
          toast(`${(e as Error).message} You won't get nearby requests without a location.`, "error");
        }
      }
      profile.setData(await rescuerApi.setAvailability(available ? "UNAVAILABLE" : "AVAILABLE"));
      toast(available ? "You're now unavailable" : "You're available. New nearby requests will appear here.");
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setBusy(false);
    }
  };

  const accept = async (a: RescuerAssignment) => {
    setBusy(true);
    try {
      await rescuerApi.accept(a.id);
      toast("Case accepted");
      navigate(`/emergencies/${a.emergency_report_id}`);
    } catch (e) {
      toast(e instanceof ApiError && e.code === "case_already_taken" ? "Another rescuer has already taken this case." : errorMessage(e), "error");
      await reloadAll();
    } finally {
      setBusy(false);
    }
  };

  if (profile.loading && !p) return <Spinner />;
  if (!p) return <ErrorBox error={profile.error} onRetry={profile.reload} />;

  if (!approved) {
    return (
      <>
        <PageHeader title="Rescue dashboard" />
        <Card className={p.approval_status === "REJECTED" ? "card-alert" : "card-accent"}>
          {p.approval_status === "PENDING" ? (
            <Empty title="Your rescuer application is waiting for approval">
              <p>An admin will review it soon. You'll get a notification when it's decided.</p>
              <Link to="/rescuer/profile" className="btn btn-ghost">Review my rescuer profile</Link>
            </Empty>
          ) : (
            <Empty title="Your rescuer application was not approved">
              {p.rejection_note && <p>Reason: {p.rejection_note}</p>}
              <p>You can still use PAWRESQ to report emergencies and use Lost & Found.</p>
            </Empty>
          )}
        </Card>
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Rescue dashboard"
        subtitle={p.last_location_updated_at ? `Location last shared ${timeAgo(p.last_location_updated_at)}` : "Location not shared yet"}
        actions={
          <button className={`switch ${available ? "on" : ""}`} onClick={toggle} disabled={busy} role="switch" aria-checked={available}>
            <span className="switch-knob" />
            {available ? "Available" : "Unavailable"}
          </button>
        }
      />
      {!available && <div className="callout mb">You're unavailable, so you won't receive new rescue requests. Switch to Available when you can help.</div>}

      <div className="stats-grid">
        <StatCard value={requests.length} text="Open requests" tone="warn" />
        <StatCard value={active.length} text="Active case" tone="info" />
        <StatCard value={history.data?.total ?? 0} text="Requests received" tone="muted" />
        <StatCard value={p.supported_animal_types.length} text="Animal types you handle" tone="brand" hint={p.supported_animal_types.map(label).join(", ")} />
      </div>

      {active.length > 0 && (
        <Card title="Your active rescue" className="card-accent">
          {active.map((a) => (
            <div key={a.id} className="row between wrap gap">
              <div>
                <strong>{a.report.report_code}</strong> · {label(a.report.animal_type)} · {label(a.report.emergency_type)}
                <div className="muted small">{a.report.address}</div>
              </div>
              <div className="row gap">
                <Badge value={a.report.status} text={EMERGENCY_STATUS_LABEL[a.report.status]} />
                <Link className="btn btn-primary" to={`/emergencies/${a.emergency_report_id}`}>Open case</Link>
              </div>
            </div>
          ))}
        </Card>
      )}

      <Tabs<Tab>
        tabs={[
          { id: "requests", text: "Requests", count: requests.length },
          { id: "active", text: "Map" },
          { id: "history", text: "History" },
        ]}
        active={tab}
        onChange={(t) => setParams({ tab: t })}
      />

      {tab === "requests" && (
        <>
          <ErrorBox error={notified.error || pending.error} onRetry={reloadAll} />
          {(notified.loading || pending.loading) && !requests.length ? (
            <Spinner />
          ) : requests.length === 0 ? (
            <Empty title="No open requests">{available ? "New requests near you will appear here automatically." : "Go available to receive requests."}</Empty>
          ) : (
            <div className="cards-grid">
              {requests.map((a) => (
                <div key={a.id} className="request-card">
                  <div className="row between">
                    <strong>{a.report.report_code}</strong>
                    {a.assignment_status === "PENDING" ? <span className="badge badge-info">Assigned by admin</span> : <span className="badge badge-warn">New request</span>}
                  </div>
                  <div className="request-title">{label(a.report.animal_type)} · {label(a.report.emergency_type)}</div>
                  <div className="muted small">{a.report.address}</div>
                  <div className="row gap small mt">
                    <span>📍 {formatKm(a.distance_km)}</span>
                    <span title={formatDateTime(a.notified_at)}>🕒 {timeAgo(a.notified_at)}</span>
                  </div>
                  <div className="row gap mt">
                    <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => accept(a)}>Accept</button>
                    <Link className="btn btn-ghost btn-sm" to={`/emergencies/${a.emergency_report_id}`}>View details</Link>
                    <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => setRejecting(a)}>Decline</button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {tab === "active" && (
        <Card title="Requests and active case on the map">
          <MapView
            height={420}
            points={[...requests, ...active].map((a) => ({
              id: a.id,
              lat: a.report.latitude,
              lng: a.report.longitude,
              color: STATUS_COLORS[a.report.status],
              popup: (
                <div>
                  <strong>{a.report.report_code}</strong><br />
                  {label(a.report.animal_type)} · {label(a.report.emergency_type)}<br />
                  <Link to={`/emergencies/${a.emergency_report_id}`}>Open</Link>
                </div>
              ),
            }))}
            center={p.latitude !== null && p.longitude !== null ? [p.latitude, p.longitude] : undefined}
          />
        </Card>
      )}

      {tab === "history" && (
        <>
          <ErrorBox error={history.error} onRetry={history.reload} />
          {history.loading && !history.data ? (
            <Spinner />
          ) : history.data?.items.length ? (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr><th>Case</th><th>Animal</th><th>Request</th><th>Case status</th><th>Distance</th><th>Received</th></tr>
                </thead>
                <tbody>
                  {history.data.items.map((a) => (
                    <tr key={a.id} className="clickable" onClick={() => navigate(`/emergencies/${a.emergency_report_id}`)}>
                      <td><strong>{a.report.report_code}</strong></td>
                      <td>{label(a.report.animal_type)} · {label(a.report.emergency_type)}</td>
                      <td><Badge value={a.assignment_status} /></td>
                      <td><Badge value={a.report.status} text={EMERGENCY_STATUS_LABEL[a.report.status]} /></td>
                      <td>{formatKm(a.distance_km)}</td>
                      <td>{formatDateTime(a.notified_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <Empty title="No rescue history yet" />
          )}
          {history.data && <Pagination page={page} pageSize={PAGE_SIZE} total={history.data.total} onPage={setPage} />}
        </>
      )}

      {rejecting && (
        <PromptDialog
          title={`Decline ${rejecting.report.report_code}?`}
          inputLabel="Reason"
          required
          confirmText="Decline"
          onClose={() => setRejecting(null)}
          onConfirm={async (reason) => {
            try {
              await rescuerApi.reject(rejecting.id, reason);
              toast("Request declined");
              await reloadAll();
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </>
  );
}
