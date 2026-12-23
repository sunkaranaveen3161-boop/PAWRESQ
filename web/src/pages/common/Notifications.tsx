import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { notificationsApi } from "../../api/endpoints";
import { useAuth } from "../../auth/AuthContext";
import { notificationLink } from "../../components/notificationLink";
import { useToast } from "../../components/Toast";
import { Empty, ErrorBox, PageHeader, Pagination, Spinner } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { formatDateTime, label, timeAgo } from "../../utils/format";
import type { NotificationItem } from "../../api/types";

const PAGE_SIZE = 20;

export function Notifications() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [page, setPage] = useState(1);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { data, error, loading, reload } = useAsync(
    () => notificationsApi.list({ unread_only: unreadOnly, page, page_size: PAGE_SIZE }),
    [page, unreadOnly],
  );
  const changed = () => window.dispatchEvent(new Event("pawresq:notifications"));

  const open = async (n: NotificationItem) => {
    if (!n.is_read) {
      await notificationsApi.markRead(n.id).catch(() => {});
      changed();
    }
    navigate(notificationLink(n, user!.role));
  };

  const readAll = async () => {
    try {
      await notificationsApi.markAllRead();
      changed();
      await reload();
      toast("All notifications marked as read");
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };

  return (
    <>
      <PageHeader
        title="Notifications"
        subtitle="Updates about your reports, rescues, matches and reminders"
        actions={
          <>
            <label className="toggle">
              <input type="checkbox" checked={unreadOnly} onChange={(e) => { setUnreadOnly(e.target.checked); setPage(1); }} />
              Unread only
            </label>
            <button className="btn btn-ghost" onClick={readAll}>Mark all read</button>
          </>
        }
      />
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data ? (
        <Spinner />
      ) : data && data.items.length === 0 ? (
        <Empty title={unreadOnly ? "No unread notifications" : "No notifications yet"} />
      ) : (
        data && (
          <div className="list">
            {data.items.map((n) => (
              <button key={n.id} className={`list-item notif ${n.is_read ? "" : "unread"}`} onClick={() => open(n)}>
                <span className="notif-dot" aria-hidden />
                <div className="grow">
                  <div className="row between">
                    <strong>{n.title}</strong>
                    <span className="muted small" title={formatDateTime(n.created_at)}>{timeAgo(n.created_at)}</span>
                  </div>
                  <p className="notif-msg">{n.message}</p>
                  <span className="muted small">{label(n.notification_type)}</span>
                </div>
              </button>
            ))}
          </div>
        )
      )}
      {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />}
    </>
  );
}
