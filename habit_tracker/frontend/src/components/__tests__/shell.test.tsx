import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, createQueryClient } from "../../App";
import { ONBOARDING_SEEN_STORAGE_KEY } from "../onboarding/OnboardingModal";
import { AuthProvider } from "../../context/AuthContext";
import { createMockSupabaseAuth, makeMockSession } from "../../test/supabaseMock";
import { ThemeProvider } from "../../context/ThemeContext";
import { Badge, Banner, Modal, StatusBadge } from "../ui";

function renderAuthenticatedApp(initialEntries: string[] = ["/"]) {
  window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
  const queryClient = createQueryClient();
  const authClient = createMockSupabaseAuth(makeMockSession("valid-shell-token"));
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

describe("ThemeProvider, Navigation Shell & UI Primitives", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/domains")) {
          return new Response(JSON.stringify([]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.includes("/dashboard")) {
          return new Response(
            JSON.stringify({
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
            }),
            {
              status: 200,
              headers: { "Content-Type": "application/json" },
            }
          );
        }
        if (url.includes("/days/")) {
          return new Response(
            JSON.stringify({
              date: "2026-03-10",
              notes: null,
              domains: [],
            }),
            {
              status: 200,
              headers: { "Content-Type": "application/json" },
            }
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

  it("defaults to dark theme, toggles to light, and persists to localStorage", async () => {
    const user = userEvent.setup();
    renderAuthenticatedApp(["/"]);

    await screen.findByRole("heading", { name: "Today" });
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("habit_tracker_theme")).toBe("dark");

    await user.click(screen.getByRole("button", { name: /switch to light mode/i }));

    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem("habit_tracker_theme")).toBe("light");
  });

  it("restores persisted light theme on load", async () => {
    window.localStorage.setItem("habit_tracker_theme", "light");
    renderAuthenticatedApp(["/"]);

    await screen.findByRole("heading", { name: "Today" });
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(screen.getByRole("button", { name: /switch to dark mode/i })).toBeInTheDocument();
  });

  it("renders desktop and mobile navigation and routes across placeholder screens", async () => {
    const user = userEvent.setup();
    renderAuthenticatedApp(["/"]);

    await screen.findByRole("heading", { name: "Today" });
    expect(screen.getByRole("navigation", { name: /primary navigation/i })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: /mobile navigation/i })).toBeInTheDocument();

    const historyLinks = screen.getAllByRole("link", { name: /history/i });
    await user.click(historyLinks[0]);
    expect(screen.getByRole("heading", { name: "History" })).toBeInTheDocument();

    const domainLinks = screen.getAllByRole("link", { name: /domains/i });
    await user.click(domainLinks[0]);
    expect(screen.getByRole("heading", { name: "Manage Domains" })).toBeInTheDocument();
  });

  it("renders semantic status badges, alert banners, and closable modal", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();

    render(
      <div>
        <StatusBadge status="WIN" />
        <StatusBadge status="MVD" />
        <StatusBadge status="LOSS" />
        <StatusBadge status={null} />
        <Badge variant="archived">Archived</Badge>
        <Banner tone="warning" title="Streak Warning">
          Two consecutive MVDs used.
        </Banner>
        <Modal open title="Confirm Action" onClose={onClose}>
          <p>Modal body content</p>
        </Modal>
      </div>
    );

    expect(screen.getByText("WIN")).toBeInTheDocument();
    expect(screen.getByText("MVD")).toBeInTheDocument();
    expect(screen.getByText("LOSS")).toBeInTheDocument();
    expect(screen.getByText("Ungraded")).toBeInTheDocument();
    expect(screen.getByText("Archived")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Two consecutive MVDs used.");
    expect(screen.getByRole("dialog", { name: "Confirm Action" })).toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
