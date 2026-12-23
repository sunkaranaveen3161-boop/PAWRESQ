import { useState } from "react";
import { errorMessage } from "../../api/client";
import { adminApi } from "../../api/endpoints";
import type { ApprovalStatus, RescuerOut } from "../../api/types";
import { useToast } from "../../components/Toast";
import { Badge, Empty, ErrorBox, PageHeader, Pagination, PromptDialog, Select, Spinner, Tabs } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { formatDateTime, label, timeAgo } from "../../utils/format";

const PAGE_SIZE = 20;

export function AdminRescuers() {
  const toast = useToast();
  const [tab, setTab] = useState<ApprovalStatus>("PENDING");
  const [availability, setAvailability] = useState<"" | "AVAILABLE" | "UNAVAILABLE">("");
  const [page, setPage] = useState(1);
  const [deciding, setDeciding] = useState<{ r: RescuerOut; to: "APPROVED" | "REJECTED" } | null>(null);
  const pendingCount = useAsync(() => adminApi.rescuers({ approval_status: "PENDING", page_size: 1 }), []);
  const { data, error, loading, reload } = useAsync(
    () => adminApi.rescuers({ approval_status: tab, availability_status: availability, page, page_size: PAGE_SIZE }),
    [tab, availability, page],
  );

  return (
    <>
      <PageHeader title="Rescuers" subtitle="Review applications and see who can take cases" />
      <div className="filters">
        <Tabs<ApprovalStatus>
          tabs={[
            { id: "PENDING", text: "Pending approval", count: pendingCount.data?.total },
            { id: "APPROVED", text: "Approved" },
            { id: "REJECTED", text: "Rejected" },
          ]}
          active={tab}
          onChange={(t) => { setTab(t); setPage(1); }}
        />
        {tab === "APPROVED" && (
          <Select value={availability} onChange={(v) => { setAvailability(v); setPage(1); }} options={["AVAILABLE", "UNAVAILABLE"] as const} placeholder="Any availability" />
        )}
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : !data || data.items.length === 0 ? (
        <Empty title={tab === "PENDING" ? "No applications waiting" : `No ${tab.toLowerCase()} rescuers`} />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Rescuer</th><th>Contact</th><th>Animals</th><th>Experience</th>
                {tab === "APPROVED" && <th>Availability</th>}
                {tab === "APPROVED" && <th>Last location</th>}
                <th>Applied</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data.items.map((r) => (
                <tr key={r.user_id}>
                  <td>
                    <strong>{r.user.name}</strong>
                    {r.user.account_status === "INACTIVE" && <> <Badge value="INACTIVE" /></>}
                    {r.address && <div className="muted small">{r.address}</div>}
                    {r.rejection_note && <div className="muted small">Note: {r.rejection_note}</div>}
                  </td>
                  <td><div>{r.user.email}</div><div className="muted small">{r.user.phone}</div></td>
                  <td>{r.supported_animal_types.map(label).join(", ")}</td>
                  <td className="truncate wide" title={r.experience ?? ""}>{r.experience || <span className="muted">—</span>}</td>
                  {tab === "APPROVED" && <td><Badge value={r.availability_status} /></td>}
                  {tab === "APPROVED" && <td>{r.last_location_updated_at ? timeAgo(r.last_location_updated_at) : "—"}</td>}
                  <td>{formatDateTime(r.created_at)}</td>
                  <td className="nowrap">
                    {tab !== "APPROVED" && <button className="btn btn-sm btn-success" onClick={() => setDeciding({ r, to: "APPROVED" })}>Approve</button>}{" "}
                    {tab !== "REJECTED" && <button className="btn btn-sm btn-ghost danger-text" onClick={() => setDeciding({ r, to: "REJECTED" })}>{tab === "APPROVED" ? "Revoke" : "Reject"}</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />}
      {deciding && (
        <PromptDialog
          title={`${deciding.to === "APPROVED" ? "Approve" : "Reject"} ${deciding.r.user.name}?`}
          message={deciding.to === "APPROVED" ? "They will be able to go available and receive rescue requests." : "They will not receive rescue requests. The note is shown to them."}
          inputLabel="Note"
          required={deciding.to === "REJECTED"}
          confirmText={deciding.to === "APPROVED" ? "Approve" : "Reject"}
          danger={deciding.to === "REJECTED"}
          onClose={() => setDeciding(null)}
          onConfirm={async (note) => {
            try {
              await adminApi.setApproval(deciding.r.user_id, deciding.to, note || null);
              toast(`${deciding.r.user.name} ${deciding.to === "APPROVED" ? "approved" : "rejected"}`);
              await Promise.all([reload(), pendingCount.reload()]);
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </>
  );
}
