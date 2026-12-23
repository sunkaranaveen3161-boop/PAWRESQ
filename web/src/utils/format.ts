// Display helpers: UTC timestamps -> local time, enum values -> readable labels.

/** Backend timestamps are UTC without a zone ("2026-12-21T14:24:54"). */
export function parseUtc(value: string | null | undefined): Date | null {
  if (!value) return null;
  const hasZone = /[zZ]|[+-]\d\d:?\d\d$/.test(value);
  const d = new Date(hasZone ? value : value + "Z");
  return Number.isNaN(d.getTime()) ? null : d;
}

export function formatDateTime(value: string | null | undefined): string {
  const d = parseUtc(value);
  return d ? d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—";
}

/** Calendar dates ("2026-12-21") are shown as-is, without time-zone conversion. */
export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const [y, m, d] = value.split("-").map(Number);
  if (!y || !m || !d) return value;
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { dateStyle: "medium" });
}

export function timeAgo(value: string | null | undefined): string {
  const d = parseUtc(value);
  if (!d) return "";
  const s = Math.round((Date.now() - d.getTime()) / 1000);
  if (s < 45) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  const days = Math.round(h / 24);
  if (days < 30) return `${days} d ago`;
  return formatDateTime(value);
}

/** Today's date as YYYY-MM-DD in the browser's time zone. */
export function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** "AWAITING_RESCUER" -> "Awaiting rescuer". */
export function label(value: string | null | undefined): string {
  if (!value) return "—";
  const s = value.replace(/_/g, " ").toLowerCase();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export const EMERGENCY_STATUS_LABEL: Record<string, string> = {
  SUBMITTED: "Submitted",
  AWAITING_RESCUER: "Looking for a rescuer",
  UNDER_REVIEW: "Admin is arranging help",
  ASSIGNED: "Rescuer assigned",
  ACCEPTED: "Rescuer accepted",
  ON_THE_WAY: "Rescuer on the way",
  RESCUED: "Rescued",
  UNABLE_TO_RESCUE: "Couldn't be rescued",
  CLOSED: "Closed",
};

/** Badge colour family for any status value. */
export function statusTone(status: string): "info" | "warn" | "danger" | "ok" | "muted" | "brand" {
  switch (status) {
    case "AWAITING_RESCUER":
    case "PENDING":
    case "NOTIFIED":
    case "SCHEDULED":
      return "warn";
    case "UNDER_REVIEW":
    case "UNABLE_TO_RESCUE":
    case "REJECTED":
    case "FAILED":
    case "INACTIVE":
    case "LOST":
      return "danger";
    case "ASSIGNED":
    case "ACCEPTED":
    case "ON_THE_WAY":
    case "SENT":
      return "info";
    case "RESCUED":
    case "APPROVED":
    case "AVAILABLE":
    case "COMPLETED":
    case "REUNITED":
    case "DONE":
    case "ACTIVE":
    case "FOUND":
      return "ok";
    case "SUBMITTED":
      return "brand";
    default:
      return "muted";
  }
}

export function formatKm(km: number | null | undefined): string {
  if (km === null || km === undefined) return "—";
  return km < 1 ? `${Math.round(km * 1000)} m` : `${km.toFixed(1)} km`;
}

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export function directionsUrl(lat: number, lng: number): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
}

/** Sends empty strings as null, so optional fields are cleared rather than set to "". */
export function blankToNull<T extends Record<string, unknown>>(obj: T): T {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(obj)) out[k] = typeof v === "string" && v.trim() === "" ? null : v;
  return out as T;
}
