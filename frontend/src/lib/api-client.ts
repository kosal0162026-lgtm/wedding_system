import type { ApiErrorBody, ApiErrorDetail, Session, Stats } from "@/types/api";

// Same-origin path. next.config.mjs forwards it to the FastAPI backend.
const BASE = "/api/v1";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

// Kept in memory only. After a page reload, call api.session() to get it back.
let csrfToken: string | null = null;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: ApiErrorDetail[];

  constructor(status: number, code: string, message: string, details: ApiErrorDetail[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

interface RequestOptions {
  method?: string;
  /** Sent as JSON. */
  body?: unknown;
  /** Sent as multipart, for example a CSV import. */
  formData?: FormData;
  signal?: AbortSignal;
}

export async function apiFetch<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, formData, signal } = options;
  const headers: Record<string, string> = {};
  let payload: BodyInit | undefined;

  if (formData) {
    payload = formData; // the browser sets the multipart boundary itself
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  if (!SAFE_METHODS.has(method) && csrfToken) {
    headers["X-CSRF-Token"] = csrfToken;
  }

  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, { method, headers, body: payload, signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "network_error", "Can't reach the server. Check your connection and try again.");
  }

  if (response.status === 204) return undefined as T;

  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const failure = (data as ApiErrorBody | null)?.error;
    throw new ApiError(
      response.status,
      failure?.code ?? "http_error",
      failure?.message ?? "Something went wrong. Try again.",
      failure?.details ?? [],
    );
  }
  return data as T;
}

export const api = {
  async login(email: string, password: string): Promise<Session> {
    const session = await apiFetch<Session>("/auth/login", { method: "POST", body: { email, password } });
    csrfToken = session.csrf_token;
    return session;
  },

  /** Returns the signed-in admin, or throws ApiError(401) when signed out. */
  async session(): Promise<Session> {
    const session = await apiFetch<Session>("/auth/me");
    csrfToken = session.csrf_token;
    return session;
  },

  async logout(): Promise<void> {
    try {
      await apiFetch<void>("/auth/logout", { method: "POST" });
    } finally {
      csrfToken = null;
    }
  },

  stats: () => apiFetch<Stats>("/admin/weddings/stats"),
};
