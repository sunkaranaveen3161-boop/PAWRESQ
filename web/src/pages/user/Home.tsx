import { Link } from "react-router-dom";
import { animalsApi, emergencyApi, lostFoundApi } from "../../api/endpoints";
import { useAuth } from "../../auth/AuthContext";
import { Badge, Card, Empty, Spinner } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { EMERGENCY_STATUS_LABEL, formatDate, label, timeAgo } from "../../utils/format";

export function Home() {
  const { user } = useAuth();
  const reports = useAsync(() => emergencyApi.mine({ page_size: 5 }), []);
  const reminders = useAsync(() => animalsApi.upcoming(30), []);
  const posts = useAsync(() => lostFoundApi.mine({ status: "ACTIVE", page_size: 5 }), []);

  return (
    <>
      <div className="hero-banner">
        <div>
          <h1>Hello, {user!.name.split(" ")[0]} 👋</h1>
          <p>Seen an animal in trouble? Report it and nearby rescuers are alerted straight away.</p>
        </div>
        <Link to="/emergencies/new" className="btn btn-danger btn-lg">🚨 Report an emergency</Link>
      </div>

      <div className="quick-grid">
        <Link to="/lost-found" className="quick"><span>🔎</span><strong>Lost & Found</strong><small>Search or post a lost or found pet</small></Link>
        <Link to="/animals" className="quick"><span>🐕</span><strong>My animals</strong><small>Health records, documents and reminders</small></Link>
        <Link to="/assistant" className="quick"><span>💬</span><strong>Care assistant</strong><small>General animal-care questions</small></Link>
        <Link to="/notifications" className="quick"><span>🔔</span><strong>Notifications</strong><small>Updates on your reports and pets</small></Link>
      </div>

      <div className="grid-2 align-start">
        <Card title="Recent emergency reports" actions={<Link to="/emergencies" className="btn btn-sm btn-ghost">View all</Link>}>
          {reports.loading && !reports.data ? (
            <Spinner />
          ) : reports.data?.items.length ? (
            <ul className="simple-list">
              {reports.data.items.map((e) => (
                <li key={e.id}>
                  <Link to={`/emergencies/${e.id}`} className="grow">
                    <strong>{e.report_code}</strong> · {label(e.animal_type)} · {label(e.emergency_type)}
                    <div className="muted small truncate">{e.address} · {timeAgo(e.created_at)}</div>
                  </Link>
                  <Badge value={e.status} text={EMERGENCY_STATUS_LABEL[e.status]} />
                </li>
              ))}
            </ul>
          ) : (
            <Empty title="You haven't reported any emergencies" />
          )}
        </Card>
        <div className="stack">
          <Card title="Upcoming pet reminders" actions={<Link to="/animals" className="btn btn-sm btn-ghost">My animals</Link>}>
            {reminders.loading && !reminders.data ? (
              <Spinner />
            ) : reminders.data?.length ? (
              <ul className="simple-list">
                {reminders.data.slice(0, 6).map((r) => (
                  <li key={r.id}>
                    <Link to={`/animals/${r.animal_profile_id}?tab=reminders`}>
                      <strong>{r.animal_name}</strong> · {r.title}
                    </Link>
                    <span className="muted small">{formatDate(r.due_date)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted">No reminders in the next 30 days.</p>
            )}
          </Card>
          <Card title="My active Lost & Found posts" actions={<Link to="/lost-found/mine" className="btn btn-sm btn-ghost">View all</Link>}>
            {posts.loading && !posts.data ? (
              <Spinner />
            ) : posts.data?.items.length ? (
              <ul className="simple-list">
                {posts.data.items.map((p) => (
                  <li key={p.id}>
                    <Link to={`/lost-found/${p.id}`}>
                      <Badge value={p.report_type} /> {p.animal_name || label(p.animal_type)} · {p.location_description}
                    </Link>
                    <span className="muted small">{formatDate(p.incident_date)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted">No active posts.</p>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
