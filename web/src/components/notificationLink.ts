import type { NotificationItem, UserRole } from "../api/types";

/** Where a notification leads when clicked (see docs/API_INTEGRATION_GUIDE.md section 7). */
export function notificationLink(n: NotificationItem, role: UserRole): string {
  const id = n.related_entity_id;
  switch (n.related_entity_type) {
    case "EMERGENCY_REPORT":
      if (role === "RESCUER" && (n.notification_type === "RESCUE_REQUEST" || n.notification_type === "RESCUE_ASSIGNED")) {
        return "/rescuer?tab=requests";
      }
      return id ? `/emergencies/${id}` : "/notifications";
    case "RESCUER":
      return role === "ADMIN" ? "/admin/rescuers" : "/rescuer/profile";
    case "LOST_FOUND_REPORT":
      return id ? `/lost-found/${id}` : "/lost-found";
    case "HEALTH_REMINDER":
      return "/animals";
    default:
      return "/notifications";
  }
}
