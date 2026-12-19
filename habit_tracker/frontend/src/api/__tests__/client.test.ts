import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiRequest, configureApiAuth, resetApiAuth } from "../client";
import { queryKeys } from "../queryKeys";

describe("apiRequest & ApiError", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    resetApiAuth();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    fetchMock.mockReset();
    resetApiAuth();
  });

  it("attaches Bearer token and serializes query params", async () => {
    configureApiAuth({ getToken: () => "jwt-token-123" });
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    const data = await apiRequest<{ ok: boolean }>("/dashboard", {
      query: { as_of: "2026-03-10", unused: undefined, empty: null },
    });

    expect(data).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/dashboard?as_of=2026-03-10");
    const headers = init?.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer jwt-token-123");
  });

  it("parses uniform {code, detail} error envelope into typed ApiError", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          code: "MVD_WEEKLY_LIMIT_EXHAUSTED",
          detail: "Weekly MVD limit (2 per calendar week) is already exhausted.",
        }),
        {
          status: 422,
          headers: { "Content-Type": "application/json" },
        }
      )
    );

    await expect(apiRequest("/days/2026-03-10/domains/1/result", { method: "PUT", body: {} })).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      code: "MVD_WEEKLY_LIMIT_EXHAUSTED",
      message: "Weekly MVD limit (2 per calendar week) is already exhausted.",
    });
  });

  it("formats Pydantic array detail on VALIDATION_ERROR into readable message", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          code: "VALIDATION_ERROR",
          detail: [{ msg: "String should have at least 8 characters" }],
        }),
        {
          status: 422,
          headers: { "Content-Type": "application/json" },
        }
      )
    );

    let caught: unknown;
    try {
      await apiRequest("/auth/register", { method: "POST", body: {}, skipAuth: true });
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(ApiError);
    expect((caught as ApiError).code).toBe("VALIDATION_ERROR");
    expect((caught as ApiError).message).toBe("String should have at least 8 characters");
  });

  it("invokes global onUnauthorized callback on 401 when auth is active", async () => {
    const onUnauthorized = vi.fn();
    configureApiAuth({ getToken: () => "expired-jwt", onUnauthorized });

    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ code: "TOKEN_EXPIRED", detail: "Access token has expired." }),
        {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }
      )
    );

    await expect(apiRequest("/auth/me")).rejects.toMatchObject({
      status: 401,
      code: "TOKEN_EXPIRED",
    });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
    expect(onUnauthorized.mock.calls[0][0]).toBeInstanceOf(ApiError);
  });

  it("does not invoke onUnauthorized when skipAuth is true", async () => {
    const onUnauthorized = vi.fn();
    configureApiAuth({ getToken: () => "existing-jwt", onUnauthorized });

    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ code: "INVALID_CREDENTIALS", detail: "Invalid username or password." }),
        {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }
      )
    );

    await expect(
      apiRequest("/auth/login", {
        method: "POST",
        formBody: new URLSearchParams({ username: "alice", password: "wrong" }),
        skipAuth: true,
      })
    ).rejects.toMatchObject({ status: 401, code: "INVALID_CREDENTIALS" });

    expect(onUnauthorized).not.toHaveBeenCalled();
    const [, init] = fetchMock.mock.calls[0];
    const headers = init?.headers as Headers;
    expect(headers.get("Authorization")).toBeNull();
    expect(headers.get("Content-Type")).toBe("application/x-www-form-urlencoded");
  });

  it("produces an actionable ApiError message for empty or plain-text 5xx responses", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response("", {
        status: 500,
        statusText: "Internal Server Error",
      })
    );

    await expect(apiRequest("/auth/register", { method: "POST", body: {}, skipAuth: true })).rejects.toMatchObject({
      name: "ApiError",
      status: 500,
      code: "UNKNOWN_ERROR",
      message:
        "Server error (500): make sure the backend API is running and database migrations (alembic upgrade head) have been applied.",
    });

    fetchMock.mockResolvedValueOnce(
      new Response("Internal Server Error", {
        status: 500,
        statusText: "Internal Server Error",
        headers: { "Content-Type": "text/plain; charset=utf-8" },
      })
    );

    await expect(apiRequest("/dashboard")).rejects.toMatchObject({
      name: "ApiError",
      status: 500,
      code: "UNKNOWN_ERROR",
      message:
        "Server error (500): make sure the backend API is running and database migrations (alembic upgrade head) have been applied.",
    });

    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ unexpected: true }), {
        status: 502,
        statusText: "Bad Gateway",
        headers: { "Content-Type": "application/json" },
      })
    );

    await expect(apiRequest("/dashboard")).rejects.toMatchObject({
      name: "ApiError",
      status: 502,
      code: "UNKNOWN_ERROR",
      message:
        "Server error (502): make sure the backend API is running and database migrations (alembic upgrade head) have been applied.",
    });
  });

  it("preserves structured JSON {code, detail} payloads on 5xx responses", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          code: "DATABASE_UNAVAILABLE",
          detail: "Primary database is temporarily unavailable.",
        }),
        {
          status: 503,
          statusText: "Service Unavailable",
          headers: { "Content-Type": "application/json" },
        }
      )
    );

    await expect(apiRequest("/dashboard")).rejects.toMatchObject({
      name: "ApiError",
      status: 503,
      code: "DATABASE_UNAVAILABLE",
      message: "Primary database is temporarily unavailable.",
    });
  });

  it("exposes deterministic TanStack Query key factories", () => {
    expect(queryKeys.dashboard("2026-03-10")).toEqual(["dashboard", "2026-03-10"]);
    expect(queryKeys.day("2026-03-10")).toEqual(["day", "2026-03-10"]);
    expect(queryKeys.domains(true)).toEqual(["domains", { includeArchived: true }]);
    expect(queryKeys.domainAnalytics(3, "2026-03-10")).toEqual([
      "domain",
      3,
      "analytics",
      "2026-03-10",
    ]);
  });
});
