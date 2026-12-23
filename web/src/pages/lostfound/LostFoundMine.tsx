import { useState } from "react";
import { Link } from "react-router-dom";
import { lostFoundApi } from "../../api/endpoints";
import type { LostFoundStatus } from "../../api/types";
import { Empty, ErrorBox, PageHeader, Pagination, Select, Spinner } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { LostFoundCard } from "./LostFoundCard";

const PAGE_SIZE = 12;

export function LostFoundMine() {
  const [status, setStatus] = useState<LostFoundStatus | "">("");
  const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useAsync(() => lostFoundApi.mine({ status, page, page_size: PAGE_SIZE }), [status, page]);
  return (
    <>
      <PageHeader
        title="My Lost & Found posts"
        actions={
          <>
            <Link to="/lost-found/new?type=LOST" className="btn btn-danger">I lost a pet</Link>
            <Link to="/lost-found/new?type=FOUND" className="btn btn-success">I found an animal</Link>
          </>
        }
      />
      <div className="filters">
        <Select value={status} onChange={(v) => { setStatus(v); setPage(1); }} options={["ACTIVE", "REUNITED", "RESOLVED"] as const} placeholder="Any status" />
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? <Spinner /> : !data || data.items.length === 0 ? <Empty title="You haven't posted anything yet" /> : (
        <div className="lf-grid">{data.items.map((r) => <LostFoundCard key={r.id} r={r} />)}</div>
      )}
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />}
    </>
  );
}
