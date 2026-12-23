/**
 * The one place the backend address comes from. In order of priority:
 *   1. window.PAWRESQ_CONFIG.API_BASE_URL  – public/config.js (dist/config.js after a build);
 *      edit it on the server to change the backend without rebuilding.
 *   2. VITE_API_BASE_URL                   – web/.env at build time.
 *   3. http://127.0.0.1:8000/api/v1        – local development default.
 */
declare global {
  interface Window {
    PAWRESQ_CONFIG?: { API_BASE_URL?: string };
  }
}

const runtime = typeof window !== "undefined" ? window.PAWRESQ_CONFIG?.API_BASE_URL : undefined;
const buildTime = import.meta.env.VITE_API_BASE_URL as string | undefined;

export const API_BASE_URL = (runtime || buildTime || "http://127.0.0.1:8000/api/v1").replace(/\/+$/, "");

/** How often to check for new notifications while the site is open (ms). */
export const NOTIFICATION_POLL_MS = 30_000;
/** How often an available rescuer's location is sent while the site is open (ms). */
export const RESCUER_LOCATION_MS = 3 * 60_000;
