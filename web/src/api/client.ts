// HTTP client for the PAWRESQ API: base URL from config, bearer tokens, automatic refresh on
// `token_expired`, and the backend's error shape ({detail, code, errors?}) as ApiError.
import { API_BASE_URL } from "../config";
import type { TokenPair } from "./types";

const ACCESS_KEY = "pawresq.access";
const REFRESH_KEY = "pawresq.refresh";

export interface FieldError {
  loc: (string | number)[];
  msg: string;
  type?: string;
}

export class ApiError extends Error {
  status: number;
  code: string;
  errors: FieldError[];

  constructor(status: number, code: string, detail: string, errors: FieldError[] = []) {
    super(detail);
    this.status = status;
    this.code = code;
    this.errors = errors;
  }

  /** Field name -> message, from a 422 validation error. */
  fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {};
    for (const e of this.errors) {
      const field = String(e.loc[e.loc.length - 1]);
      out[field] = e.msg.replace(/^Value error, /, "");
    }
    return out;
  }
}

/** Turns any thrown value into a message to show the user. */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.errors.length) {
      return err.errors.map((e) => `${e.loc[e.loc.length - 1]}: ${e.msg.replace(/^Value error, /, "")}`).join("; ");
    }
    return err.message;
  }
  if (err instanceof TypeError) {
    return "Can't reach the PAWRESQ server. Check that the backend is running and that this site's address is listed in the backend's CORS_ORIGINS.";
  }
  return err instanceof Error ? err.message : String(err);
}

// --------------------------------------------------------------------------- token storage

export const tokens = {
  get access() {
    return localStorage.getItem(ACCESS_KEY);
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY);
  },
  save(pair: { access_token: string; refresh_token: string }) {
    localStorage.setItem(ACCESS_KEY, pair.access_token);
    localStorage.setItem(REFRESH_KEY, pair.refresh_token);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

/** Called when the session can't be renewed (the auth context logs the user out). */
let onSessionExpired: () => void = () => {};
export function setSessionExpiredHandler(fn: () => void) {
  onSessionExpired = fn;
}

// One refresh at a time, even if several requests fail together.
let refreshing: Promise<boolean> | null = null;

async function refreshTokens(): Promise<boolean> {
  const refresh = tokens.refresh;
  if (!refresh) return false;
  refreshing ??= (async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!res.ok) return false;
      tokens.save((await res.json()) as TokenPair);
      return true;
    } catch {
      return false;
    } finally {
      setTimeout(() => (refreshing = null), 0);
    }
  })();
  return refreshing;
}

// --------------------------------------------------------------------------- requests

type Query = Record<string, string | number | boolean | null | undefined>;

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: unknown;
  query?: Query;
  auth?: boolean; // default true
}

function buildUrl(path: string, query?: Query): string {
  const url = new URL(API_BASE_URL + path);
  for (const [k, v] of Object.entries(query ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  return url.toString();
}

async function parseError(res: Response): Promise<ApiError> {
  let data: { detail?: unknown; code?: string; errors?: FieldError[] } = {};
  try {
    data = await res.json();
  } catch {
    /* not JSON */
  }
  const detail = typeof data.detail === "string" ? data.detail : res.statusText || `HTTP ${res.status}`;
  return new ApiError(res.status, data.code ?? "http_error", detail, data.errors ?? []);
}

export async function request<T>(path: string, opts: RequestOptions = {}, retried = false): Promise<T> {
  const { method = "GET", body, query, auth = true } = opts;
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth && tokens.access) headers.Authorization = `Bearer ${tokens.access}`;

  const res = await fetch(buildUrl(path, query), {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (res.ok) {
    if (res.status === 204) return undefined as T;
    const text = await res.text();
    return (text ? JSON.parse(text) : undefined) as T;
  }

  const err = await parseError(res);
  if (res.status === 401 && auth) {
    if (err.code === "token_expired" && !retried && (await refreshTokens())) {
      return request<T>(path, opts, true);
    }
    if (tokens.access) {
      tokens.clear();
      onSessionExpired();
    }
  }
  throw err;
}

export const api = {
  get: <T>(path: string, query?: Query) => request<T>(path, { query }),
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: "POST", body: body ?? {} }),
  put: <T>(path: string, body?: unknown) => request<T>(path, { method: "PUT", body: body ?? {} }),
  del: <T = void>(path: string) => request<T>(path, { method: "DELETE" }),
};
