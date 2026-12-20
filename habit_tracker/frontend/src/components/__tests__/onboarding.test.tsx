import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, createQueryClient } from "../../App";
import { AuthProvider } from "../../context/AuthContext";
import { createMockSupabaseAuth, makeMockSession } from "../../test/supabaseMock";
import { ThemeProvider } from "../../context/ThemeContext";
import { ONBOARDING_SEEN_STORAGE_KEY } from "../onboarding/OnboardingModal";

function renderAppWithOnboarding(initialEntries: string[] = ["/"]) {
  const queryClient = createQueryClient();
  const authClient = createMockSupabaseAuth(makeMockSession("valid-onboarding-token"));
  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider authClient={authClient}>
          <MemoryRouter initialEntries={initialEntries}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("Interactive New-User Onboarding Cards", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/dashboard")) {
          return new Response(
            JSON.stringify({
              as_of: "2026-03-10",
              primary_domains: [],
              secondary_domains: [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        if (url.includes("/days/")) {
          return new Response(
            JSON.stringify({
              date: "2026-03-10",
              notes: null,
              domains: [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        return new Response(
          JSON.stringify({ user_id: 1, email: "varun@example.com", display_name: "Varun" }),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }
        );
      })
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("auto-opens once for new authenticated users, supports 4-step navigation via Next/Back/dots, persists dismissal on Done, and reopens via Guide button", async () => {
    const user = userEvent.setup();
    renderAppWithOnboarding(["/"]);

    // Auto-opens on Step 1
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(within(dialog).getByRole("heading", { name: "Welcome & Domains" })).toBeInTheDocument();
    expect(within(dialog).getByText(/3 primary domains/i)).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: /^back$/i })).toBeDisabled();

    // Next -> Step 2
    await user.click(within(dialog).getByRole("button", { name: /^next$/i }));
    expect(within(dialog).getByRole("heading", { name: "Tasks & Daily Logs" })).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: /^back$/i })).toBeEnabled();

    // Back -> Step 1
    await user.click(within(dialog).getByRole("button", { name: /^back$/i }));
    expect(within(dialog).getByRole("heading", { name: "Welcome & Domains" })).toBeInTheDocument();

    // Clickable step indicator dot -> Step 3
    await user.click(within(dialog).getByRole("button", { name: /step 3: grading & streaks/i }));
    expect(within(dialog).getByRole("heading", { name: "Grading & Streaks" })).toBeInTheDocument();

    // Next -> Step 4 (MVD)
    await user.click(within(dialog).getByRole("button", { name: /^next$/i }));
    expect(
      within(dialog).getByRole("heading", { name: "MVD (Minimum Viable Day)" })
    ).toBeInTheDocument();

    // Done closes dialog and persists localStorage key
    await user.click(within(dialog).getByRole("button", { name: /^done$/i }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(window.localStorage.getItem(ONBOARDING_SEEN_STORAGE_KEY)).toBe("true");

    // Reopen anytime from navbar Guide button (resets back to Step 1)
    await user.click(screen.getByRole("button", { name: /open guide/i }));
    const reopenedDialog = await screen.findByRole("dialog");
    expect(
      within(reopenedDialog).getByRole("heading", { name: "Welcome & Domains" })
    ).toBeInTheDocument();

    // Skip closes it cleanly
    await user.click(within(reopenedDialog).getByRole("button", { name: /^skip$/i }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("does not auto-open when onboarding has already been seen", async () => {
    window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
    renderAppWithOnboarding(["/"]);

    await screen.findByRole("heading", { name: "Today" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
