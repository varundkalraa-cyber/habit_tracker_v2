import { QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, createQueryClient } from "../../App";
import { apiRequest } from "../../api/client";
import { ONBOARDING_SEEN_STORAGE_KEY } from "../../components/onboarding/OnboardingModal";
import { AuthProvider, SESSION_EXPIRED_MESSAGE } from "../../context/AuthContext";
import { ThemeProvider } from "../../context/ThemeContext";
import {
  createMockSupabaseAuth,
  makeMockAuthError,
  makeMockSession,
  type MockSupabaseAuth,
} from "../../test/supabaseMock";

function renderApp(
  initialEntries: string[] = ["/"],
  authClient: MockSupabaseAuth = createMockSupabaseAuth()
) {
  const queryClient = createQueryClient();
  return {
    queryClient,
    authClient,
    ...render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider authClient={authClient}>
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

describe("Supabase Auth: Email + Password, Google OAuth, Session Sync & 401 Recovery", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    window.localStorage.clear();
    window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
    fetchMock.mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/dashboard")) {
        return jsonResponse({
          as_of: "2026-03-10",
          primary_domains: [
            {
              domain_id: 1,
              domain_name: "Coding",
              description: null,
              is_primary: true,
              minimum: 1,
              graded_today: false,
              today_status: null,
              today_mvd_reason: null,
              analytics: {
                domain_id: 1,
                current_streak: 0,
                evaluation_cutoff: "2026-03-09",
                weekly_misses: 0,
                weekly_mvd: 0,
                weekly_mvd_remaining: 2,
                consecutive_mvd_warning: false,
                window_reset_warning: false,
              },
            },
          ],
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

  it("redirects unauthenticated users from protected routes to /login without calling FastAPI", async () => {
    renderApp(["/"]);

    expect(await screen.findByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /continue with google/i })).toBeInTheDocument();
    expect(screen.queryByLabelText(/username/i)).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("signs in with Email + Password, validates via /auth/me with Bearer token, and displays display_name in nav", async () => {
    const user = userEvent.setup();
    const authClient = createMockSupabaseAuth();
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          user_id: 7,
          email: "varun@example.com",
          display_name: "Varun Kalra",
        },
        200
      )
    );

    renderApp(["/login"], authClient);

    await user.type(await screen.findByLabelText("Email"), "varun@example.com");
    await user.type(screen.getByLabelText("Password"), "secret1234");
    await user.click(screen.getByRole("button", { name: "Sign In" }));

    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    expect(screen.getByText("Varun Kalra")).toBeInTheDocument();
    expect(authClient.signInWithPassword).toHaveBeenCalledWith({
      email: "varun@example.com",
      password: "secret1234",
    });

    const [meUrl, meInit] = fetchMock.mock.calls[0];
    expect(meUrl).toBe("/api/auth/me");
    expect((meInit?.headers as Headers).get("Authorization")).toBe(
      "Bearer supabase-signin-jwt"
    );
  });

  it("falls back to email in navigation bar when display_name is null", async () => {
    const authClient = createMockSupabaseAuth(makeMockSession("persisted-jwt"));
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          user_id: 8,
          email: "solo@example.com",
          display_name: null,
        },
        200
      )
    );

    renderApp(["/"], authClient);

    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    expect(screen.getByText("solo@example.com")).toBeInTheDocument();
  });

  it("shows Supabase auth error banner on invalid sign-in credentials without session-expired notice", async () => {
    const user = userEvent.setup();
    const authClient = createMockSupabaseAuth();
    authClient.signInWithPassword.mockResolvedValueOnce({
      data: { session: null },
      error: makeMockAuthError("Invalid login credentials", 400),
    });

    renderApp(["/login"], authClient);

    await user.type(await screen.findByLabelText("Email"), "varun@example.com");
    await user.type(screen.getByLabelText("Password"), "wrongpass");
    await user.click(screen.getByRole("button", { name: "Sign In" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Invalid login credentials");
    expect(screen.queryByText(SESSION_EXPIRED_MESSAGE)).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("validates Email + Password sign-up inputs, surfaces Supabase errors, and signs in immediately on success", async () => {
    const user = userEvent.setup();
    const authClient = createMockSupabaseAuth();
    renderApp(["/login"], authClient);

    await user.click(await screen.findByRole("tab", { name: /sign up/i }));

    // Client-side validation for invalid email
    await user.type(screen.getByLabelText("Email"), "not-an-email");
    await user.type(screen.getByLabelText("Password"), "secret1234");
    await user.click(screen.getByRole("button", { name: "Sign Up" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Please enter a valid email address.");
    expect(authClient.signUp).not.toHaveBeenCalled();

    // Client-side validation for short password
    await user.clear(screen.getByLabelText("Email"));
    await user.type(screen.getByLabelText("Email"), "new@example.com");
    await user.clear(screen.getByLabelText("Password"));
    await user.type(screen.getByLabelText("Password"), "123");
    await user.click(screen.getByRole("button", { name: "Sign Up" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Password must be at least 6 characters."
    );
    expect(authClient.signUp).not.toHaveBeenCalled();

    // Supabase duplicate email error
    authClient.signUp.mockResolvedValueOnce({
      data: { session: null },
      error: makeMockAuthError("User already registered", 422),
    });
    await user.clear(screen.getByLabelText("Password"));
    await user.type(screen.getByLabelText("Password"), "secret1234");
    await user.click(screen.getByRole("button", { name: "Sign Up" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("User already registered");

    // Successful sign-up with immediate session -> /auth/me -> Today
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          user_id: 9,
          email: "new@example.com",
          display_name: null,
        },
        200
      )
    );
    await user.click(screen.getByRole("button", { name: "Sign Up" }));

    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    expect(screen.getByText("new@example.com")).toBeInTheDocument();
    expect(authClient.signUp).toHaveBeenLastCalledWith({
      email: "new@example.com",
      password: "secret1234",
    });
  });

  it("initiates Google OAuth with window.location.origin redirect and handles post-OAuth SIGNED_IN session", async () => {
    const user = userEvent.setup();
    const authClient = createMockSupabaseAuth();
    renderApp(["/login"], authClient);

    await user.click(await screen.findByRole("button", { name: /continue with google/i }));

    expect(authClient.signInWithOAuth).toHaveBeenCalledWith({
      provider: "google",
      options: { redirectTo: window.location.origin },
    });

    // Simulate returning from Google OAuth redirect where Supabase emits SIGNED_IN
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          user_id: 12,
          email: "googleuser@example.com",
          display_name: "Google User",
        },
        200
      )
    );
    await act(async () => {
      authClient.emitAuthStateChange("SIGNED_IN", makeMockSession("google-oauth-jwt"));
    });

    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    expect(screen.getByText("Google User")).toBeInTheDocument();
  });

  it("shows error banner when Google OAuth initiation fails", async () => {
    const user = userEvent.setup();
    const authClient = createMockSupabaseAuth();
    authClient.signInWithOAuth.mockResolvedValueOnce({
      data: { provider: "google", url: null },
      error: makeMockAuthError("Provider not enabled", 400),
    });

    renderApp(["/login"], authClient);

    await user.click(await screen.findByRole("button", { name: /continue with google/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Provider not enabled");
  });

  it("surfaces a visible error banner on /login when getSession() returns an OAuth callback error", async () => {
    const authClient = createMockSupabaseAuth();
    authClient.getSession.mockResolvedValueOnce({
      data: { session: null },
      error: makeMockAuthError("access_denied: User cancelled sign-in", 400),
    });

    renderApp(["/"], authClient);

    expect(await screen.findByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("access_denied: User cancelled sign-in");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("updates Bearer token on TOKEN_REFRESHED events for subsequent FastAPI requests", async () => {
    const authClient = createMockSupabaseAuth(makeMockSession("initial-jwt"));
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          user_id: 1,
          email: "varun@example.com",
          display_name: "Varun",
        },
        200
      )
    );

    renderApp(["/"], authClient);
    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();

    await act(async () => {
      authClient.emitAuthStateChange("TOKEN_REFRESHED", makeMockSession("refreshed-jwt"));
    });

    fetchMock.mockResolvedValueOnce(jsonResponse({ ok: true }, 200));
    await apiRequest("/dashboard");

    const lastCall = fetchMock.mock.calls[fetchMock.mock.calls.length - 1];
    expect((lastCall[1]?.headers as Headers).get("Authorization")).toBe("Bearer refreshed-jwt");
  });

  it("signs out cleanly, clears TanStack Query cache, and redirects to /login with session-expired banner on global 401", async () => {
    const authClient = createMockSupabaseAuth(makeMockSession("live-jwt"));
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          user_id: 1,
          email: "varun@example.com",
          display_name: "Varun",
        },
        200
      )
    );

    const { queryClient } = renderApp(["/"], authClient);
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
    expect(authClient.signOut).toHaveBeenCalledTimes(1);
    expect(queryClient.getQueryData(["dashboard", "2026-03-10"])).toBeUndefined();
  });

  it("signs out explicitly via navigation button, clearing Supabase session and TanStack Query cache without session-expired notice", async () => {
    const user = userEvent.setup();
    const authClient = createMockSupabaseAuth(makeMockSession("live-jwt"));
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          user_id: 1,
          email: "varun@example.com",
          display_name: "Varun",
        },
        200
      )
    );

    const { queryClient } = renderApp(["/"], authClient);
    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    queryClient.setQueryData(["dashboard", "2026-03-10"], { cached: true });

    await user.click(screen.getByRole("button", { name: /sign out/i }));

    expect(await screen.findByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(authClient.signOut).toHaveBeenCalledTimes(1);
    expect(queryClient.getQueryData(["dashboard", "2026-03-10"])).toBeUndefined();
    expect(screen.queryByText(SESSION_EXPIRED_MESSAGE)).not.toBeInTheDocument();
  });

  it("clears expired persisted Supabase session on boot when /auth/me returns 401 and shows session-expired banner", async () => {
    const authClient = createMockSupabaseAuth(makeMockSession("expired-boot-jwt"));
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ code: "TOKEN_EXPIRED", detail: "Access token has expired." }, 401)
    );

    renderApp(["/"], authClient);

    expect(await screen.findByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(SESSION_EXPIRED_MESSAGE);
    expect(authClient.signOut).toHaveBeenCalledTimes(1);
  });

  it("preserves Supabase session and keeps user in-app on transient 5xx boot error without bouncing to /login", async () => {
    const authClient = createMockSupabaseAuth(makeMockSession("still-valid-jwt"));
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ code: "UNKNOWN_ERROR", detail: "Service temporarily unavailable." }, 503)
    );

    renderApp(["/"], authClient);

    expect(await screen.findByRole("heading", { name: "Today" })).toBeInTheDocument();
    expect(authClient.signOut).not.toHaveBeenCalled();
    expect(screen.queryByText(SESSION_EXPIRED_MESSAGE)).not.toBeInTheDocument();
  });

  it("attempts refreshSession() on 401 and stays logged in when refresh succeeds", async () => {
    const authClient = createMockSupabaseAuth(makeMockSession("expired-jwt"));
    authClient.refreshSession.mockResolvedValueOnce({
      data: { session: makeMockSession("fresh-refreshed-jwt") },
      error: null,
    });

    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({ code: "TOKEN_EXPIRED", detail: "Access token has expired." }, 401)
      )
      .mockResolvedValueOnce(
        jsonResponse(
          {
            user_id: 1,
            email: "varun@example.com",
            display_name: "Varun Refreshed",
          },
          200
        )
      );

    renderApp(["/"], authClient);

    expect(await screen.findByText("Varun Refreshed")).toBeInTheDocument();
    expect(authClient.refreshSession).toHaveBeenCalledTimes(1);
    expect(authClient.signOut).not.toHaveBeenCalled();
    expect(screen.queryByText(SESSION_EXPIRED_MESSAGE)).not.toBeInTheDocument();
  });
});
