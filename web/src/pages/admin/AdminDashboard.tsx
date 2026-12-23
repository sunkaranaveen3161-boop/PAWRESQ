import { Link } from "react-router-dom";
import { adminApi } from "../../api/endpoints";
import { EMERGENCY_STATUSES } from "../../api/types";
import { EmergencyTable } from "../../components/EmergencyTable";
import { MapView, STATUS_COLORS } from "../../components/MapView";
import { Card, Empty, ErrorBox, PageHeader, Spinner, StatCard } from "../../components/ui";
import { useAsync, useInterval } from "../../hooks/useAsync";
import { EMERGENCY_STATUS_LABEL, formatDateTime, label } from "../../utils/format";

export function AdminDashboard() {
  const stats = useAsync(() => adminApi.stats(), []);
  const review = useAsync(() => adminApi.emergencies({ status: "UNDER_REVIEW", page_size: 10 }), []);
  const recent = useAsync(() => adminApi.emergencies({ page_size: 100 }), []);
  useInterval(() => void Promise.all([stats.reload(), review.reload(), recent.reload()]), 30_000);

  const s = stats.data;
  if (stats.loading && !s) return <Spinner />;
  if (!s) return <ErrorBox error={stats.error} onRetry={stats.reload} />;
  const open = (recent.data?.items ?? []).filter((e) => e.status !== "CLOSED");
  const max = Math.max(1, ...EMERGENCY_STATUSES.map((st) => s.emergencies.by_status[st] ?? 0));

  return (
    <>
      <PageHeader title="Dashboard" subtitle={`PAWRESQ at a glance · updated ${formatDateTime(s.generated_at)}`} />

      <div className="stats-grid">
        <StatCard value={s.emergencies.total} text="Total emergency reports" hint={`${s.emergencies.last_24_hours} in the last 24 h · ${s.emergencies.last_7_days} in 7 days`} />
        <StatCard value={s.emergencies.open} text="Open cases" tone="info" />
        <StatCard value={s.emergencies.needs_admin} text="Need admin action" tone="danger" hint="Under review" />
        <StatCard value={s.emergencies.by_status.AWAITING_RESCUER ?? 0} text="Awaiting a rescuer" tone="warn" />
        <StatCard value={(s.emergencies.by_status.ACCEPTED ?? 0) + (s.emergencies.by_status.ON_THE_WAY ?? 0) + (s.emergencies.by_status.ASSIGNED ?? 0)} text="Active rescues" tone="info" />
        <StatCard value={s.emergencies.by_status.RESCUED ?? 0} text="Rescued (not yet closed)" tone="ok" />
        <StatCard value={s.rescuers.available_now} text="Rescuers available now" tone="ok" hint={`${s.rescuers.by_approval.APPROVED ?? 0} approved in total`} />
        <StatCard value={s.rescuers.by_approval.PENDING ?? 0} text="Pending rescuer approvals" tone="warn" />
      </div>

      {s.emergencies.needs_admin > 0 && (
        <Card title="⚠ Cases waiting for an admin" className="card-alert" actions={<Link className="btn btn-sm btn-ghost" to="/admin/emergencies?status=UNDER_REVIEW">View all</Link>}>
          {review.data?.items.length ? <EmergencyTable items={review.data.items} /> : <Spinner />}
        </Card>
      )}

      <div className="grid-2 align-start">
        <Card title="Open cases on the map" actions={<Link className="btn btn-sm btn-ghost" to="/admin/emergencies">All emergencies</Link>}>
          {recent.loading && !recent.data ? (
            <Spinner />
          ) : open.length ? (
            <MapView
              height={360}
              points={open.map((e) => ({
                id: e.id,
                lat: e.latitude,
                lng: e.longitude,
                color: STATUS_COLORS[e.status],
                popup: (
                  <div>
                    <strong>{e.report_code}</strong> · {EMERGENCY_STATUS_LABEL[e.status]}<br />
                    {label(e.animal_type)} · {label(e.emergency_type)}<br />
                    <Link to={`/emergencies/${e.id}`}>Open case</Link>
                  </div>
                ),
              }))}
            />
          ) : (
            <Empty title="No open cases" />
          )}
          <div className="legend">
            {["AWAITING_RESCUER", "UNDER_REVIEW", "ACCEPTED", "ON_THE_WAY", "RESCUED"].map((st) => (
              <span key={st}><i style={{ background: STATUS_COLORS[st] }} /> {EMERGENCY_STATUS_LABEL[st]}</span>
            ))}
          </div>
        </Card>
        <div className="stack">
          <Card title="Emergencies by status">
            <div className="bars">
              {EMERGENCY_STATUSES.filter((st) => st !== "SUBMITTED").map((st) => {
                const n = s.emergencies.by_status[st] ?? 0;
                return (
                  <Link key={st} to={`/admin/emergencies?status=${st}`} className="bar-row">
                    <span className="bar-label">{EMERGENCY_STATUS_LABEL[st]}</span>
                    <span className="bar-track"><span className="bar-fill" style={{ width: `${(n / max) * 100}%`, background: STATUS_COLORS[st] }} /></span>
                    <span className="bar-value">{n}</span>
                  </Link>
                );
              })}
            </div>
          </Card>
          <Card title="Users and Lost & Found">
            <div className="mini-stats">
              <div><strong>{s.users.total}</strong><span>Users in total</span></div>
              <div><strong>{s.users.by_role.USER ?? 0}</strong><span>Public users</span></div>
              <div><strong>{s.users.by_role.RESCUER ?? 0}</strong><span>Rescuers</span></div>
              <div><strong>{s.users.new_last_7_days}</strong><span>New this week</span></div>
              <div><strong>{s.lost_found.active_lost}</strong><span>Active lost posts</span></div>
              <div><strong>{s.lost_found.active_found}</strong><span>Active found posts</span></div>
              <div><strong>{s.lost_found.reunited}</strong><span>Reunited</span></div>
              <div><strong>{s.lost_found.matches_suggested}</strong><span>Matches suggested</span></div>
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
