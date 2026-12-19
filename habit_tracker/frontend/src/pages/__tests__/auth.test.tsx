import { QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, createQueryClient } from "../../App";
import { apiRequest } from "../../api/client";
import { ONBOARDING_SEEN_STORAGE_KEY } from "../../components/onboarding/OnboardingModal";
import {
  AUTH_TOKEN_STORAGE_KEY,
  AuthProvider,
  SESSION_EXPIRED_MESSAGE,
} from "../../context/AuthContext";
import { ThemeProvider } from "../../context/ThemeContext";

function renderApp(initialEntries: string[] = ["/"]) {
  const queryClient = createQueryClient();
  return {
    queryClient,
    ...render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider>
            <MemoryRouter initialEntries={initialEntries}>
              <AppRoutes />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    ),
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("JWT Authentication, Session Verification, Login & Register", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    window.localStorage.clear();
    window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
    fetchMock.mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/dashboard")) {
        return jsonResponse({
          as_of: "2026-03-10",
          primary_domains: [],
          secondary_domains: [],
        });
      }
      if (url.includes("/days/")) {
        return jsonResponse({
          date: "2026-03-10",
          notes: null,
          domains: [],
        });
      }
      throw new Error(`Unexpected unmocked fetch: ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    fetchMock.mockReset();
  });

  it("redirects unauthenticated users from protected routes to /login", async () => {
    renderApp(["/"]);

    expect(await screen.findByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("logs in via OAuth2 form body, persists token, and displays username in nav", async () => {
    const user = userEvent.setup();
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ access_token: "jwt-abc", token_type: "bearer" }, 200))
      .mockResolvedValueOnce(jsonResponse({ user_id: 7, username: "varun" }, 200));

    renderApp(["/login"]);

    await user.type(screen.getByLabelText("Username"), "varun");
    await user.type(screen.getByLabelText("Password"), "secret1234");
    await user.click(screen.getByRole("button", { name: "Sign In" }));

    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    expect(screen.getByText("varun")).toBeInTheDocument();
    expect(window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBe("jwt-abc");

    const [loginUrl, loginInit] = fetchMock.mock.calls[0];
    expect(loginUrl).toBe("/api/auth/login");
    expect((loginInit?.headers as Headers).get("Content-Type")).toBe(
      "application/x-www-form-urlencoded"
    );
    expect(loginInit?.body?.toString()).toContain("username=varun");
  });

  it("shows 401 INVALID_CREDENTIALS error banner without triggering session-expired notice", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        { code: "INVALID_CREDENTIALS", detail: "Invalid username or password." },
        401
      )
    );

    renderApp(["/login"]);

    await user.type(screen.getByLabelText("Username"), "varun");
    await user.type(screen.getByLabelText("Password"), "wrongpass");
    await user.click(screen.getByRole("button", { name: "Sign In" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Invalid username or password.");
    expect(screen.queryByText(SESSION_EXPIRED_MESSAGE)).not.toBeInTheDocument();
  });

  it("validates register inputs, surfaces 409 USERNAME_ALREADY_EXISTS, and registers + auto-logins", async () => {
    const user = userEvent.setup();
    renderApp(["/login"]);

    await user.click(screen.getByRole("tab", { name: /register/i }));

    // Client-side validation for short password
    await user.type(screen.getByLabelText("Username"), "varun");
    await user.type(screen.getByLabelText("Password"), "short");
    await user.click(screen.getByRole("button", { name: "Register" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Password must be at least 8 characters.");
    expect(fetchMock).not.toHaveBeenCalled();

    // Backend 422 VALIDATION_ERROR envelope
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          code: "VALIDATION_ERROR",
          detail: [{ msg: "Username must be at most 60 characters" }],
        },
        422
      )
    );
    await user.clear(screen.getByLabelText("Password"));
    await user.type(screen.getByLabelText("Password"), "longpassword123");
    await user.click(screen.getByRole("button", { name: "Register" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Username must be at most 60 characters"
    );

    // Backend 409 duplicate username
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ code: "USERNAME_ALREADY_EXISTS", detail: "Username is already taken." }, 409)
    );
    await user.click(screen.getByRole("button", { name: "Register" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Username is already taken.");

    // Successful register -> auto-login -> /auth/me -> Today
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ user_id: 9, username: "newuser" }, 201))
      .mockResolvedValueOnce(jsonResponse({ access_token: "jwt-new", token_type: "bearer" }, 200))
      .mockResolvedValueOnce(jsonResponse({ user_id: 9, username: "newuser" }, 200));

    await user.clear(screen.getByLabelText("Username"));
    await user.type(screen.getByLabelText("Username"), "newuser");
    await user.click(screen.getByRole("button", { name: "Register" }));

    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    expect(screen.getByText("newuser")).toBeInTheDocument();
    expect(window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBe("jwt-new");
  });

  it("verifies stored token on boot via /auth/me and redirects authenticated user off /login", async () => {
    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "persisted-jwt");
    fetchMock.mockResolvedValueOnce(jsonResponse({ user_id: 1, username: "varun" }, 200));

    renderApp(["/login"]);

    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    expect(screen.getByText("varun")).toBeInTheDocument();
  });

  it("clears expired stored token on boot and shows session-expired banner on /login", async () => {
    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "expired-jwt");
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ code: "TOKEN_EXPIRED", detail: "Access token has expired." }, 401)
    );

    renderApp(["/"]);

    expect(await screen.findByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(SESSION_EXPIRED_MESSAGE);
    expect(window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull();
  });

  it("globally logs out and redirects to /login on mid-session 401 TOKEN_EXPIRED", async () => {
    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "live-jwt");
    fetchMock.mockResolvedValueOnce(jsonResponse({ user_id: 1, username: "varun" }, 200));

    const { queryClient } = renderApp(["/"]);
    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    queryClient.setQueryData(["dashboard", "2026-03-10"], { stale: true });

    fetchMock.mockResolvedValueOnce(
      jsonResponse({ code: "TOKEN_EXPIRED", detail: "Access token has expired." }, 401)
    );

    await act(async () => {
      await expect(apiRequest("/dashboard")).rejects.toMatchObject({
        status: 401,
        code: "TOKEN_EXPIRED",
      });
    });

    expect(await screen.findByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(SESSION_EXPIRED_MESSAGE);
    expect(window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull();
    expect(queryClient.getQueryData(["dashboard", "2026-03-10"])).toBeUndefined();
  });

  it("signs out explicitly via navigation button without showing session-expired banner", async () => {
    const user = userEvent.setup();
    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "live-jwt");
    fetchMock.mockResolvedValueOnce(jsonResponse({ user_id: 1, username: "varun" }, 200));

    renderApp(["/"]);
    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /sign out/i }));

    expect(await screen.findByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBeNull();
    expect(screen.queryByText(SESSION_EXPIRED_MESSAGE)).not.toBeInTheDocument();
  });

  it("preserves stored token on transient 5xx boot error without showing session-expired banner", async () => {
    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "still-valid-jwt");
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ code: "UNKNOWN_ERROR", detail: "Service temporarily unavailable." }, 503)
    );

    renderApp(["/"]);

    expect(await screen.findByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)).toBe("still-valid-jwt");
    expect(screen.queryByText(SESSION_EXPIRED_MESSAGE)).not.toBeInTheDocument();
  });
});
