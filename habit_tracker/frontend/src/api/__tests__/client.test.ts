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

  it("attaches Bearer token, X-Timezone header, and serializes query params", async () => {
    const tzSpy = vi
      .spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions")
      .mockReturnValue({ timeZone: "Asia/Kolkata" } as Intl.ResolvedDateTimeFormatOptions);
    try {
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
      expect(headers.get("X-Timezone")).toBe("Asia/Kolkata");
    } finally {
      tzSpy.mockRestore();
    }
  });

  it("omits X-Timezone header when browser timezone cannot be resolved", async () => {
    const tzSpy = vi
      .spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions")
      .mockReturnValue({ timeZone: "" } as Intl.ResolvedDateTimeFormatOptions);
    try {
      fetchMock.mockResolvedValueOnce(
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      );

      await apiRequest<{ ok: boolean }>("/days/2026-12-31", {
        method: "PUT",
        body: { notes: "hello" },
      });

      const [, init] = fetchMock.mock.calls[0];
      const headers = init?.headers as Headers;
      expect(headers.get("X-Timezone")).toBeNull();
    } finally {
      tzSpy.mockRestore();
    }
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
      await apiRequest("/domains", { method: "POST", body: {}, skipAuth: true });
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
        JSON.stringify({ code: "UNAUTHORIZED", detail: "Missing bearer token." }),
        {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }
      )
    );

    await expect(
      apiRequest("/auth/me", {
        method: "POST",
        formBody: new URLSearchParams({ key: "value" }),
        skipAuth: true,
      })
    ).rejects.toMatchObject({ status: 401, code: "UNAUTHORIZED" });

    expect(onUnauthorized).not.toHaveBeenCalled();
    const [, init] = fetchMock.mock.calls[0];
    const headers = init?.headers as Headers;
    expect(headers.get("Authorization")).toBeNull();
    expect(headers.get("Content-Type")).toBe("application/x-www-form-urlencoded");
  });

  it.each([
    {
      label: "empty 500 response",
      path: "/domains",
      options: { method: "POST" as const, body: {}, skipAuth: true },
      body: "",
      status: 500,
      statusText: "Internal Server Error",
      headers: undefined,
    },
    {
      label: "plain-text 500 response",
      path: "/dashboard",
      options: undefined,
      body: "Internal Server Error",
      status: 500,
      statusText: "Internal Server Error",
      headers: { "Content-Type": "text/plain; charset=utf-8" },
    },
    {
      label: "unstructured JSON 502 response",
      path: "/dashboard",
      options: undefined,
      body: JSON.stringify({ unexpected: true }),
      status: 502,
      statusText: "Bad Gateway",
      headers: { "Content-Type": "application/json" },
    },
  ])(
    "produces an actionable ApiError message for $label",
    async ({ path, options, body, status, statusText, headers }) => {
      fetchMock.mockResolvedValueOnce(
        new Response(body, {
          status,
          statusText,
          headers,
        })
      );

      const expectedMessage = `Server error (${status}): make sure the backend API is running and database migrations (alembic upgrade head) have been applied.`;
      await expect(apiRequest(path, options)).rejects.toMatchObject({
        name: "ApiError",
        status,
        code: "UNKNOWN_ERROR",
        message: expectedMessage,
        rawDetail: expectedMessage,
      });
    }
  );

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
      rawDetail: "Primary database is temporarily unavailable.",
    });
  });

  it("preserves detail-only JSON payloads on 5xx responses without dev-setup overwrite", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          detail: "Upstream worker timed out.",
        }),
        {
          status: 500,
          statusText: "Internal Server Error",
          headers: { "Content-Type": "application/json" },
        }
      )
    );

    await expect(apiRequest("/dashboard")).rejects.toMatchObject({
      name: "ApiError",
      status: 500,
      code: "UNKNOWN_ERROR",
      message: "Upstream worker timed out.",
      rawDetail: "Upstream worker timed out.",
    });
  });

  it("preserves code-only JSON payloads on 5xx responses with statusText fallback", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          code: "DATABASE_UNAVAILABLE",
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
      message: "Service Unavailable",
      rawDetail: "Service Unavailable",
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
