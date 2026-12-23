import { useCallback, useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { notificationsApi, rescuerApi } from "../api/endpoints";
import type { UserRole } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { NOTIFICATION_POLL_MS, RESCUER_LOCATION_MS } from "../config";
import { useInterval } from "../hooks/useAsync";
import { getPosition } from "../hooks/useGeolocation";
import { label } from "../utils/format";

interface NavItem {
  to: string;
  text: string;
  icon: string;
  end?: boolean;
}

const USER_NAV: NavItem[] = [
  { to: "/home", text: "Home", icon: "🏠" },
  { to: "/emergencies/new", text: "Report emergency", icon: "🚨" },
  { to: "/emergencies", text: "My reports", icon: "📋", end: true },
  { to: "/lost-found", text: "Lost & Found", icon: "🔎" },
  { to: "/animals", text: "My animals", icon: "🐕" },
  { to: "/assistant", text: "Care assistant", icon: "💬" },
];

const RESCUER_NAV: NavItem[] = [
  { to: "/rescuer", text: "Rescue dashboard", icon: "🚑", end: true },
  { to: "/rescuer/profile", text: "Rescuer profile", icon: "📇" },
  { to: "/emergencies/new", text: "Report emergency", icon: "🚨" },
  { to: "/emergencies", text: "My reports", icon: "📋", end: true },
  { to: "/lost-found", text: "Lost & Found", icon: "🔎" },
  { to: "/animals", text: "My animals", icon: "🐕" },
  { to: "/assistant", text: "Care assistant", icon: "💬" },
];

const ADMIN_NAV: NavItem[] = [
  { to: "/admin", text: "Dashboard", icon: "📊", end: true },
  { to: "/admin/emergencies", text: "Emergencies", icon: "🚨" },
  { to: "/admin/rescuers", text: "Rescuers", icon: "🚑" },
  { to: "/admin/users", text: "Users", icon: "👥" },
  { to: "/lost-found", text: "Lost & Found", icon: "🔎" },
  { to: "/assistant", text: "Care assistant", icon: "💬" },
];

const NAV: Record<UserRole, NavItem[]> = { USER: USER_NAV, RESCUER: RESCUER_NAV, ADMIN: ADMIN_NAV };

/** While an approved rescuer is AVAILABLE and the site is open, send their location regularly. */
function useRescuerHeartbeat(enabled: boolean) {
  const [available, setAvailable] = useState(false);
  const check = useCallback(async () => {
    try {
      const p = await rescuerApi.profile();
      const on = p.approval_status === "APPROVED" && p.availability_status === "AVAILABLE";
      setAvailable(on);
      if (on) {
        const pos = await getPosition();
        await rescuerApi.setLocation(pos.latitude, pos.longitude);
      }
    } catch {
      /* location blocked or offline: the dashboard shows the details */
    }
  }, []);
  useEffect(() => {
    if (enabled) void check();
  }, [enabled, check]);
  useInterval(() => void check(), enabled ? RESCUER_LOCATION_MS : null);
  return available;
}

export function Layout() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [unread, setUnread] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);
  const role = user!.role;
  const available = useRescuerHeartbeat(role === "RESCUER");

  const refreshUnread = useCallback(() => {
    notificationsApi.unreadCount().then((r) => setUnread(r.unread)).catch(() => {});
  }, []);
  useEffect(refreshUnread, [refreshUnread, location.pathname]);
  useInterval(refreshUnread, NOTIFICATION_POLL_MS);
  useEffect(() => {
    window.addEventListener("pawresq:notifications", refreshUnread);
    return () => window.removeEventListener("pawresq:notifications", refreshUnread);
  }, [refreshUnread]);
  useEffect(() => setMenuOpen(false), [location.pathname]);

  return (
    <div className={`shell ${menuOpen ? "menu-open" : ""}`}>
      <aside className="sidebar">
        <div className="brand">
          <img src="/favicon.svg" alt="" width={34} height={34} />
          <div>
            <div className="brand-name">PAWRESQ</div>
            <div className="brand-sub">{role === "ADMIN" ? "Admin console" : role === "RESCUER" ? "Rescuer" : "Animal rescue"}</div>
          </div>
        </div>
        <nav>
          {NAV[role].map((item) => (
            <NavLink key={item.to + item.text} to={item.to} end={item.end} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              <span className="nav-icon" aria-hidden>{item.icon}</span>
              {item.text}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          {role === "RESCUER" && (
            <div className={`presence ${available ? "on" : ""}`}>
              <span className="dot" /> {available ? "Available – sharing location" : "Not available"}
            </div>
          )}
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <button className="icon-btn menu-btn" onClick={() => setMenuOpen((o) => !o)} aria-label="Menu">
            ☰
          </button>
          <div className="topbar-spacer" />
          <button className="icon-btn bell" onClick={() => navigate("/notifications")} aria-label={`Notifications, ${unread} unread`}>
            🔔{unread > 0 && <span className="bell-count">{unread > 99 ? "99+" : unread}</span>}
          </button>
          <div className="user-menu">
            <button className="user-chip" onClick={() => navigate("/profile")}>
              <span className="avatar">{user!.name.charAt(0).toUpperCase()}</span>
              <span className="user-chip-text">
                <span>{user!.name}</span>
                <span className="muted small">{label(role)}</span>
              </span>
            </button>
            <button className="btn btn-sm btn-ghost" onClick={async () => { await signOut(); navigate("/login"); }}>
              Log out
            </button>
          </div>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
      <div className="scrim" onClick={() => setMenuOpen(false)} />
    </div>
  );
}
