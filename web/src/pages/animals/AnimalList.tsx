import { useState } from "react";
import { Link } from "react-router-dom";
import { animalsApi } from "../../api/endpoints";
import { ANIMAL_TYPES, type AnimalType } from "../../api/types";
import { Empty, ErrorBox, PageHeader, Pagination, Select, Spinner } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { formatDate, label } from "../../utils/format";

const PAGE_SIZE = 12;

export function AnimalList() {
  const [type, setType] = useState<AnimalType | "">("");
  const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useAsync(() => animalsApi.list({ animal_type: type, page, page_size: PAGE_SIZE }), [type, page]);
  const upcoming = useAsync(() => animalsApi.upcoming(14), []);

  return (
    <>
      <PageHeader
        title="My animals"
        subtitle="Private health records, documents and reminders for your pets. Only you can see them."
        actions={<Link to="/animals/new" className="btn btn-primary">＋ Add animal</Link>}
      />
      {upcoming.data && upcoming.data.length > 0 && (
        <div className="callout mb">
          <strong>Coming up:</strong>{" "}
          {upcoming.data.slice(0, 3).map((r, i) => (
            <span key={r.id}>
              {i > 0 && " · "}
              <Link to={`/animals/${r.animal_profile_id}?tab=reminders`}>{r.animal_name}: {r.title}</Link> ({formatDate(r.due_date)})
            </span>
          ))}
        </div>
      )}
      <div className="filters">
        <Select value={type} onChange={(v) => { setType(v); setPage(1); }} options={ANIMAL_TYPES} placeholder="All animals" />
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : !data || data.items.length === 0 ? (
        <Empty title="No animals yet">
          <p>Add your pet to keep vaccinations, vet visits and documents in one place.</p>
          <Link to="/animals/new" className="btn btn-primary">Add your first animal</Link>
        </Empty>
      ) : (
        <div className="lf-grid">
          {data.items.map((a) => (
            <Link key={a.id} to={`/animals/${a.id}`} className="lf-card">
              <div className="lf-thumb">
                {a.profile_photo ? <img src={a.profile_photo.url} alt="" /> : <span aria-hidden>🐾</span>}
              </div>
              <div className="lf-body">
                <div className="row between">
                  <strong>{a.animal_name}</strong>
                  <span className="muted small">{a.animal_code}</span>
                </div>
                <div className="muted small">{label(a.animal_type)}{a.breed ? ` · ${a.breed}` : ""} · {label(a.gender)}</div>
                <div className="small">
                  {a.next_reminder ? <>⏰ {a.next_reminder.title} · {formatDate(a.next_reminder.due_date)}</> : <span className="muted">No upcoming reminders</span>}
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />}
    </>
  );
}
