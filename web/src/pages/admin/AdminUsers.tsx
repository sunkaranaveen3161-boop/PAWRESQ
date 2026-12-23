import { useState } from "react";
import { errorMessage } from "../../api/client";
import { adminApi } from "../../api/endpoints";
import type { User, UserRole } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { useToast } from "../../components/Toast";
import { Badge, Empty, ErrorBox, PageHeader, Pagination, PromptDialog, Select, Spinner } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { formatDateTime, label } from "../../utils/format";

const PAGE_SIZE = 20;

export function AdminUsers() {
  const toast = useToast();
  const { user: me } = useAuth();
  const [role, setRole] = useState<UserRole | "">("");
  const [status, setStatus] = useState<"" | "ACTIVE" | "INACTIVE">("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [target, setTarget] = useState<User | null>(null);
  const { data, error, loading, reload } = useAsync(() => adminApi.users({ role, status, search: query, page, page_size: PAGE_SIZE }), [role, status, query, page]);

  return (
    <>
      <PageHeader title="Users" subtitle="Everyone registered on PAWRESQ" />
      <div className="filters">
        <Select value={role} onChange={(v) => { setRole(v); setPage(1); }} options={["USER", "RESCUER", "ADMIN"] as const} placeholder="All roles" />
        <Select value={status} onChange={(v) => { setStatus(v); setPage(1); }} options={["ACTIVE", "INACTIVE"] as const} placeholder="Any status" />
        <form onSubmit={(e) => { e.preventDefault(); setQuery(search.trim()); setPage(1); }} className="search">
          <input placeholder="Search name, email or phone" value={search} onChange={(e) => setSearch(e.target.value)} />
          <button className="btn btn-secondary">Search</button>
        </form>
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : !data || data.items.length === 0 ? (
        <Empty title="No users found" />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr><th>Name</th><th>Email</th><th>Phone</th><th>Role</th><th>Status</th><th>Joined</th><th /></tr>
            </thead>
            <tbody>
              {data.items.map((u) => (
                <tr key={u.id}>
                  <td><strong>{u.name}</strong></td>
                  <td>{u.email}</td>
                  <td>{u.phone ?? "—"}</td>
                  <td>{label(u.role)}</td>
                  <td><Badge value={u.account_status} /></td>
                  <td>{formatDateTime(u.created_at)}</td>
                  <td className="nowrap">
                    {u.id !== me!.id && (
                      <button className={`btn btn-sm ${u.account_status === "ACTIVE" ? "btn-ghost danger-text" : "btn-success"}`} onClick={() => setTarget(u)}>
                        {u.account_status === "ACTIVE" ? "Deactivate" : "Activate"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />}
      {target && (
        <PromptDialog
          title={`${target.account_status === "ACTIVE" ? "Deactivate" : "Activate"} ${target.name}?`}
          message={target.account_status === "ACTIVE" ? "They will be logged out everywhere and can't log in until reactivated." : "They will be able to log in again."}
          confirmText={target.account_status === "ACTIVE" ? "Deactivate" : "Activate"}
          danger={target.account_status === "ACTIVE"}
          onClose={() => setTarget(null)}
          onConfirm={async () => {
            try {
              await adminApi.setUserStatus(target.id, target.account_status === "ACTIVE" ? "INACTIVE" : "ACTIVE");
              toast("Account updated");
              await reload();
            } catch (e) {
              throw new Error(errorMessage(e));
            }
          }}
        />
      )}
    </>
  );
}
