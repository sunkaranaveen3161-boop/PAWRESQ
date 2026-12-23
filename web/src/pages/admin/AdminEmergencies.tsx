import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { adminApi } from "../../api/endpoints";
import { ANIMAL_TYPES, EMERGENCY_STATUSES, EMERGENCY_TYPES, type AnimalType, type EmergencyStatus, type EmergencyType } from "../../api/types";
import { EmergencyTable } from "../../components/EmergencyTable";
import { MapView, STATUS_COLORS } from "../../components/MapView";
import { Empty, ErrorBox, PageHeader, Pagination, Select, Spinner, Tabs } from "../../components/ui";
import { useAsync, useInterval } from "../../hooks/useAsync";
import { EMERGENCY_STATUS_LABEL, label } from "../../utils/format";

const PAGE_SIZE = 20;

export function AdminEmergencies() {
  const [params, setParams] = useSearchParams();
  const status = (params.get("status") ?? "") as EmergencyStatus | "";
  const [animal, setAnimal] = useState<AnimalType | "">("");
  const [type, setType] = useState<EmergencyType | "">("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [view, setView] = useState<"list" | "map">("list");
  const { data, error, loading, reload } = useAsync(
    () => adminApi.emergencies({ status, animal_type: animal, emergency_type: type, search: query, page, page_size: PAGE_SIZE }),
    [status, animal, type, query, page],
  );
  useInterval(() => void reload(), 30_000);

  return (
    <>
      <PageHeader title="Emergencies" subtitle="Every reported case. Open a case to assign or reassign a rescuer, or close it." />
      <div className="filters">
        <Select value={status} onChange={(v) => { setParams(v ? { status: v } : {}); setPage(1); }} options={EMERGENCY_STATUSES} placeholder="All statuses" format={(s) => EMERGENCY_STATUS_LABEL[s]} />
        <Select value={animal} onChange={(v) => { setAnimal(v); setPage(1); }} options={ANIMAL_TYPES} placeholder="All animals" />
        <Select value={type} onChange={(v) => { setType(v); setPage(1); }} options={EMERGENCY_TYPES} placeholder="All situations" />
        <form onSubmit={(e) => { e.preventDefault(); setQuery(search.trim()); setPage(1); }} className="search">
          <input placeholder="Search code or address" value={search} onChange={(e) => setSearch(e.target.value)} />
          <button className="btn btn-secondary">Search</button>
        </form>
        <Tabs<"list" | "map"> tabs={[{ id: "list", text: "List" }, { id: "map", text: "Map" }]} active={view} onChange={setView} />
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : !data || data.items.length === 0 ? (
        <Empty title="No emergencies match these filters" />
      ) : view === "list" ? (
        <EmergencyTable items={data.items} />
      ) : (
        <MapView
          height={520}
          points={data.items.map((e) => ({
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
      )}
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />}
    </>
  );
}
