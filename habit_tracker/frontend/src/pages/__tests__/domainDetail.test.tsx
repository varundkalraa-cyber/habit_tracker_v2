import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, createQueryClient } from "../../App";
import { ONBOARDING_SEEN_STORAGE_KEY } from "../../components/onboarding/OnboardingModal";
import type {
  DomainAnalyticsResponse,
  DomainResponse,
  DomainResultResponse,
} from "../../api/types";
import { AuthProvider } from "../../context/AuthContext";
import { createMockSupabaseAuth, makeMockSession } from "../../test/supabaseMock";
import { ThemeProvider } from "../../context/ThemeContext";
import { getLocalToday } from "../../utils/date";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function makeDomain(overrides: Partial<DomainResponse> = {}): DomainResponse {
  return {
    domain_id: 1,
    domain_name: "Coding",
    description: "Daily software engineering practice",
    is_primary: true,
    minimum: 2,
    is_active: true,
    created_at: "2026-01-01T00:00:00Z",
    user_id: 1,
    ...overrides,
  };
}

function makeAnalytics(overrides: Partial<DomainAnalyticsResponse> = {}): DomainAnalyticsResponse {
  return {
    domain_id: 1,
    current_streak: 6,
    misses: 3,
    misses_in_week: 1,
    mvd_in_week: 1,
    weekly_misses: 1,
    weekly_mvd: 1,
    window_reset: false,
    consecutive_mvd_warning: false,
    remaining_mvd_this_week: 1,
    graded_today: true,
    evaluation_cutoff: getLocalToday(),
    ...overrides,
  };
}

function renderDomainDetailApp(initialPath = "/domains/1") {
  window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
  const queryClient = createQueryClient();
  const authClient = createMockSupabaseAuth(makeMockSession("valid-detail-token"));
  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider authClient={authClient}>
          <MemoryRouter initialEntries={[initialPath]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("Domain Detail Analytics View", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("fetches domain, analytics with local as_of, and results, displaying live metrics and active warning banners", async () => {
    const today = getLocalToday();
    const requestedUrls: string[] = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        requestedUrls.push(url);
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.endsWith("/domains/1")) {
          return jsonResponse(makeDomain());
        }
        if (url.includes("/domains/1/analytics")) {
          return jsonResponse(
            makeAnalytics({
              current_streak: 5,
              misses: 4,
              weekly_misses: 2,
              weekly_mvd: 2,
              remaining_mvd_this_week: 0,
              graded_today: false,
              evaluation_cutoff: "2026-03-09",
              window_reset: true,
              consecutive_mvd_warning: true,
            })
          );
        }
        if (url.includes("/domains/1/results")) {
          return jsonResponse([] satisfies DomainResultResponse[]);
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainDetailApp("/domains/1");

    expect(await screen.findByRole("heading", { name: "Coding" })).toBeInTheDocument();
    expect(
      requestedUrls.some((url) => url.includes(`/domains/1/analytics?as_of=${today}`))
    ).toBe(true);

    // Metrics
    expect(screen.getByText("Current Streak")).toBeInTheDocument();
    expect(screen.getByText("5")).toBeInTheDocument();
    expect(screen.getByText("Total Misses")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText("Weekly Misses")).toBeInTheDocument();
    expect(screen.getByText("Weekly MVDs")).toBeInTheDocument();
    expect(screen.getByText("Remaining MVDs")).toBeInTheDocument();
    expect(screen.getByText("0 / 2")).toBeInTheDocument();
    expect(screen.getByText("Evaluation Cutoff")).toBeInTheDocument();
    expect(screen.getByText("2026-03-09")).toBeInTheDocument();
    expect(screen.getByText("Graded Today")).toBeInTheDocument();
    expect(screen.getByText("No")).toBeInTheDocument();

    // Active warnings
    expect(screen.getByText(/Window Reset Warning/i)).toBeInTheDocument();
    expect(screen.getByText(/Consecutive MVD Warning/i)).toBeInTheDocument();
  });

  it("renders analytics cleanly for an Archived Domain with an Archived badge", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.endsWith("/domains/9")) {
          return jsonResponse(
            makeDomain({
              domain_id: 9,
              domain_name: "Old Piano",
              is_primary: false,
              is_active: false,
            })
          );
        }
        if (url.includes("/domains/9/analytics")) {
          return jsonResponse(makeAnalytics({ domain_id: 9, current_streak: 0, graded_today: false }));
        }
        if (url.includes("/domains/9/results")) {
          return jsonResponse([]);
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainDetailApp("/domains/9");

    expect(await screen.findByRole("heading", { name: "Old Piano" })).toBeInTheDocument();
    expect(screen.getByText("Archived")).toBeInTheDocument();
    expect(screen.getByText("Secondary")).toBeInTheDocument();
  });

  it("shows a clear not-found state on 404 DOMAIN_NOT_FOUND", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        return jsonResponse(
          { code: "DOMAIN_NOT_FOUND", detail: "Domain not found." },
          404
        );
      })
    );

    renderDomainDetailApp("/domains/999");

    expect(await screen.findByRole("heading", { name: /domain not found/i })).toBeInTheDocument();
    expect(screen.getByText("Domain not found.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /back to domains/i })).toHaveAttribute(
      "href",
      "/domains"
    );
  });

  it("displays chronological DomainResult history with mvd_reason, filters by start_date/end_date, and surfaces 422 INVALID_DATE_RANGE", async () => {
    const user = userEvent.setup();
    const resultsRequests: string[] = [];

    const allResults: DomainResultResponse[] = [
      { domain_id: 1, user_id: 1, date: "2026-03-01", status: "WIN", mvd_reason: null },
      {
        domain_id: 1,
        user_id: 1,
        date: "2026-03-02",
        status: "MVD",
        mvd_reason: "Recovering from fever",
      },
      { domain_id: 1, user_id: 1, date: "2026-03-03", status: "LOSS", mvd_reason: null },
    ];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.endsWith("/domains/1")) {
          return jsonResponse(makeDomain());
        }
        if (url.includes("/domains/1/analytics")) {
          return jsonResponse(makeAnalytics());
        }
        if (url.includes("/domains/1/results")) {
          resultsRequests.push(url);
          const parsed = new URL(url, "http://localhost");
          const startDate = parsed.searchParams.get("start_date");
          const endDate = parsed.searchParams.get("end_date");
          if (startDate && endDate && startDate > endDate) {
            return jsonResponse(
              {
                code: "INVALID_DATE_RANGE",
                detail: "start_date must be less than or equal to end_date.",
              },
              422
            );
          }
          const filtered = allResults.filter((row) => {
            if (startDate && row.date < startDate) return false;
            if (endDate && row.date > endDate) return false;
            return true;
          });
          return jsonResponse(filtered);
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainDetailApp("/domains/1");

    // Chronological table renders all rows with mvd_reason and links to History
    const table = await screen.findByRole("table", { name: /domain result history/i });
    const rows = within(table).getAllByRole("row");
    // 1 header row + 3 data rows
    expect(rows).toHaveLength(4);
    expect(rows[1]).toHaveTextContent("2026-03-01");
    expect(rows[1]).toHaveTextContent("WIN");
    expect(rows[2]).toHaveTextContent("2026-03-02");
    expect(rows[2]).toHaveTextContent("MVD");
    expect(rows[2]).toHaveTextContent("Recovering from fever");
    expect(rows[3]).toHaveTextContent("2026-03-03");
    expect(rows[3]).toHaveTextContent("LOSS");
    expect(within(rows[2]).getByRole("link", { name: "2026-03-02" })).toHaveAttribute(
      "href",
      "/history/2026-03-02"
    );

    // Apply a valid date range filter
    const startInput = screen.getByLabelText(/start date/i);
    const endInput = screen.getByLabelText(/end date/i);
    fireEvent.change(startInput, { target: { value: "2026-03-02" } });
    fireEvent.change(endInput, { target: { value: "2026-03-02" } });
    await user.click(screen.getByRole("button", { name: /apply filter/i }));

    expect(
      resultsRequests.some((url) =>
        url.includes("start_date=2026-03-02&end_date=2026-03-02")
      )
    ).toBe(true);
    const filteredTable = await screen.findByRole("table", { name: /domain result history/i });
    expect(within(filteredTable).getAllByRole("row")).toHaveLength(2);
    expect(within(filteredTable).getByText("Recovering from fever")).toBeInTheDocument();

    // Apply an invalid range -> 422 INVALID_DATE_RANGE banner displayed cleanly
    fireEvent.change(startInput, { target: { value: "2026-03-10" } });
    fireEvent.change(endInput, { target: { value: "2026-03-01" } });
    await user.click(screen.getByRole("button", { name: /apply filter/i }));

    expect(await screen.findByText(/invalid date range/i)).toBeInTheDocument();
    expect(
      screen.getByText("start_date must be less than or equal to end_date.")
    ).toBeInTheDocument();
    // Analytics header remains visible
    expect(screen.getByRole("heading", { name: "Coding" })).toBeInTheDocument();

    // Clear filter restores full history
    await user.click(screen.getByRole("button", { name: /clear/i }));
    const restoredTable = await screen.findByRole("table", { name: /domain result history/i });
    expect(within(restoredTable).getAllByRole("row")).toHaveLength(4);
  });
});
