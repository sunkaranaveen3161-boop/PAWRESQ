import { useState } from "react";
import { Link } from "react-router-dom";
import { emergencyApi } from "../../api/endpoints";
import { EMERGENCY_STATUSES, type EmergencyStatus } from "../../api/types";
import { EmergencyTable } from "../../components/EmergencyTable";
import { Empty, ErrorBox, PageHeader, Pagination, Select, Spinner } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { EMERGENCY_STATUS_LABEL } from "../../utils/format";

const PAGE_SIZE = 15;

export function MyReports() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<EmergencyStatus | "">("");
  const { data, error, loading, reload } = useAsync(() => emergencyApi.mine({ status, page, page_size: PAGE_SIZE }), [page, status]);

  return (
    <>
      <PageHeader
        title="My emergency reports"
        subtitle="Track what happens to each animal you reported"
        actions={<Link to="/emergencies/new" className="btn btn-danger">🚨 New report</Link>}
      />
      <div className="filters">
        <Select value={status} onChange={(v) => { setStatus(v); setPage(1); }} options={EMERGENCY_STATUSES} placeholder="All statuses" format={(s) => EMERGENCY_STATUS_LABEL[s]} />
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : data && data.items.length === 0 ? (
        <Empty title="No reports yet">
          <p>Seen an animal that needs help?</p>
          <Link to="/emergencies/new" className="btn btn-danger">Report an emergency</Link>
        </Empty>
      ) : (
        data && <EmergencyTable items={data.items} />
      )}
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />}
    </>
  );
}
