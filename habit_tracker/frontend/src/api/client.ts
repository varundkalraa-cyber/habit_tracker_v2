import { getLocalTimeZone } from "../utils/date";
import type { ApiErrorCodeValue } from "./types";

const DEFAULT_API_BASE_URL = "/api";

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL as string | undefined;
  const base = configured && configured.trim().length > 0 ? configured.trim() : DEFAULT_API_BASE_URL;
  return base.replace(/\/+$/, "");
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: ApiErrorCodeValue;
  readonly rawDetail: unknown;

  constructor(status: number, code: ApiErrorCodeValue, message: string, rawDetail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.rawDetail = rawDetail ?? message;
  }
}

type TokenGetter = () => string | null;
type UnauthorizedHandler = (error: ApiError) => void;

let tokenGetter: TokenGetter = () => null;
let unauthorizedHandler: UnauthorizedHandler | null = null;

export function configureApiAuth(options: {
  getToken: TokenGetter;
  onUnauthorized?: UnauthorizedHandler | null;
}): void {
  tokenGetter = options.getToken;
  unauthorizedHandler = options.onUnauthorized ?? null;
}

export function resetApiAuth(): void {
  tokenGetter = () => null;
  unauthorizedHandler = null;
}

function formatErrorDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail.trim().length > 0) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const messages = detail
      .map((item) => {
        if (typeof item === "object" && item !== null && "msg" in item) {
          const msg = (item as { msg?: unknown }).msg;
          return typeof msg === "string" ? msg : null;
        }
        return null;
      })
      .filter((msg): msg is string => msg !== null);
    if (messages.length > 0) {
      return messages.join("; ");
    }
  }
  return fallback;
}

export interface ApiRequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  formBody?: URLSearchParams;
  query?: Record<string, string | number | boolean | null | undefined>;
  token?: string | null;
  skipAuth?: boolean;
  signal?: AbortSignal;
}

function buildUrl(path: string, query?: ApiRequestOptions["query"]): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const base = `${getApiBaseUrl()}${normalizedPath}`;
  if (!query) {
    return base;
  }
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null) {
      params.set(key, String(value));
    }
  }
  const queryString = params.toString();
  return queryString ? `${base}?${queryString}` : base;
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const {
    method = "GET",
    body,
    formBody,
    query,
    token,
    skipAuth = false,
    signal,
  } = options;

  const headers = new Headers();
  headers.set("Accept", "application/json");

  const localTimeZone = getLocalTimeZone();
  if (localTimeZone) {
    headers.set("X-Timezone", localTimeZone);
  }

  const resolvedToken = skipAuth ? null : token !== undefined ? token : tokenGetter();
  if (resolvedToken) {
    headers.set("Authorization", `Bearer ${resolvedToken}`);
  }

  let requestBody: BodyInit | undefined;
  if (formBody !== undefined) {
    headers.set("Content-Type", "application/x-www-form-urlencoded");
    requestBody = formBody;
  } else if (body !== undefined) {
    headers.set("Content-Type", "application/json");
    requestBody = JSON.stringify(body);
  }

  const response = await fetch(buildUrl(path, query), {
    method,
    headers,
    body: requestBody,
    signal,
  });

  if (!response.ok) {
    let code: ApiErrorCodeValue = "UNKNOWN_ERROR";
    let message = response.statusText || `Request failed with status ${response.status}`;
    let rawDetail: unknown = message;
    let hasStructuredJsonError = false;

    const contentType = response.headers.get("content-type") ?? "";
    if (contentType.includes("application/json")) {
      try {
        const payload = (await response.json()) as { code?: unknown; detail?: unknown } | null;
        if (payload && typeof payload === "object") {
          const hasCode = typeof payload.code === "string" && payload.code.trim().length > 0;
          if (hasCode) {
            code = payload.code as string;
          }
          const formattedDetail = formatErrorDetail(payload.detail, "");
          if (formattedDetail.length > 0) {
            rawDetail = payload.detail;
            message = formattedDetail;
          }
          hasStructuredJsonError = hasCode || formattedDetail.length > 0;
        }
      } catch {
        // Keep fallback message when body is not valid JSON
      }
    }

    if (response.status >= 500 && !hasStructuredJsonError) {
      message = `Server error (${response.status}): make sure the backend API is running and database migrations (alembic upgrade head) have been applied.`;
      rawDetail = message;
    }

    const error = new ApiError(response.status, code, message, rawDetail);
    if (response.status === 401 && !skipAuth && unauthorizedHandler) {
      unauthorizedHandler(error);
    }
    throw error;
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}
