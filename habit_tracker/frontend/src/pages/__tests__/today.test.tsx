import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, createQueryClient } from "../../App";
import { ONBOARDING_SEEN_STORAGE_KEY } from "../../components/onboarding/OnboardingModal";
import type {
  DashboardDomainItem,
  DashboardResponse,
  DayDetailResponse,
  DayDomainView,
  DayTaskView,
  DomainAnalyticsResponse,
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

function makeAnalytics(overrides: Partial<DomainAnalyticsResponse> = {}): DomainAnalyticsResponse {
  return {
    domain_id: 1,
    current_streak: 4,
    misses: 1,
    misses_in_week: 1,
    mvd_in_week: 0,
    weekly_misses: 1,
    weekly_mvd: 0,
    window_reset: false,
    consecutive_mvd_warning: false,
    remaining_mvd_this_week: 2,
    graded_today: false,
    evaluation_cutoff: "2026-03-09",
    ...overrides,
  };
}

function makeDashboardItem(overrides: Partial<DashboardDomainItem> = {}): DashboardDomainItem {
  const domainId = overrides.domain_id ?? 1;
  return {
    domain_id: domainId,
    domain_name: "Coding",
    description: "Daily engineering work",
    is_primary: true,
    minimum: 2,
    graded_today: false,
    today_status: null,
    today_mvd_reason: null,
    analytics: makeAnalytics({ domain_id: domainId, ...(overrides.analytics ?? {}) }),
    ...overrides,
  };
}

function makeTask(overrides: Partial<DayTaskView> = {}): DayTaskView {
  return {
    task_id: 101,
    description: "Ship feature PR",
    is_mvd: true,
    is_active: true,
    completed: null,
    feedback: null,
    ...overrides,
  };
}

function makeDayDomain(overrides: Partial<DayDomainView> = {}): DayDomainView {
  return {
    domain_id: 1,
    domain_name: "Coding",
    description: "Daily engineering work",
    is_primary: true,
    minimum: 2,
    is_active: true,
    result: null,
    tasks: [makeTask()],
    ...overrides,
  };
}

function renderTodayApp(initialEntries: string[] = ["/"]) {
  window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
  const queryClient = createQueryClient();
  const authClient = createMockSupabaseAuth(makeMockSession("valid-today-token"));
  const utils = render(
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
  return { ...utils, queryClient };
}

describe("Unified Today + Dashboard Check-In & Grading View", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("fetches dashboard and day using local today, renders Primary before Secondary Domains, and saves Day.notes", async () => {
    const user = userEvent.setup();
    const today = getLocalToday();
    let savedNotes: string | null = "Morning check-in";

    const dashboard: DashboardResponse = {
      as_of: today,
      primary_domains: [
        makeDashboardItem({ domain_id: 1, domain_name: "Coding", is_primary: true }),
      ],
      secondary_domains: [
        makeDashboardItem({
          domain_id: 2,
          domain_name: "Reading",
          is_primary: false,
          minimum: 1,
        }),
      ],
    };

    const dayDetail: DayDetailResponse = {
      date: today,
      notes: savedNotes,
      domains: [
        makeDayDomain({
          domain_id: 1,
          domain_name: "Coding",
          is_primary: true,
          tasks: [makeTask({ task_id: 10, description: "Write unit tests" })],
        }),
        makeDayDomain({
          domain_id: 2,
          domain_name: "Reading",
          is_primary: false,
          minimum: 1,
          tasks: [makeTask({ task_id: 20, description: "Read 20 pages", is_mvd: false })],
        }),
      ],
    };

    const requestedUrls: string[] = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      requestedUrls.push(`${method} ${url}`);

      if (url === "/api/auth/me") {
        return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
      }
      if (url === `/api/dashboard?as_of=${today}` && method === "GET") {
        return jsonResponse(dashboard);
      }
      if (url === `/api/days/${today}` && method === "GET") {
        return jsonResponse({ ...dayDetail, notes: savedNotes });
      }
      if (url === `/api/days/${today}` && method === "PUT") {
        const body = JSON.parse(String(init?.body ?? "{}")) as { notes: string | null };
        savedNotes = body.notes;
        return jsonResponse({
          user_id: 1,
          date: today,
          notes: savedNotes,
          created_at: `${today}T08:00:00Z`,
        });
      }
      throw new Error(`Unexpected fetch: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    renderTodayApp(["/"]);

    expect(await screen.findByRole("heading", { name: "Today", level: 1 })).toBeInTheDocument();
    expect(await screen.findByText("Coding")).toBeInTheDocument();
    expect(requestedUrls).toContain(`GET /api/dashboard?as_of=${today}`);
    expect(requestedUrls).toContain(`GET /api/days/${today}`);

    const primarySection = await screen.findByRole("region", { name: /primary domains/i });
    const secondarySection = screen.getByRole("region", { name: /secondary domains/i });
    expect(
      primarySection.compareDocumentPosition(secondarySection) & Node.DOCUMENT_POSITION_FOLLOWING
    ).toBeTruthy();

    expect(within(primarySection).getByRole("heading", { name: "Coding" })).toBeInTheDocument();
    expect(within(secondarySection).getByRole("heading", { name: "Reading" })).toBeInTheDocument();

    const notesInput = screen.getByLabelText(/day notes/i);
    expect(notesInput).toHaveValue("Morning check-in");

    await user.clear(notesInput);
    await user.type(notesInput, "Felt focused after coffee");
    await user.click(screen.getByRole("button", { name: /save notes/i }));

    expect(await screen.findByText(/notes saved/i)).toBeInTheDocument();
    expect(savedNotes).toBe("Felt focused after coffee");
    expect(requestedUrls).toContain(`PUT /api/days/${today}`);
  });

  it("renders a clear empty state linking to Manage Domains when no active Domains exist", async () => {
    const today = getLocalToday();
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url === "/api/auth/me") {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url === `/api/dashboard?as_of=${today}`) {
          return jsonResponse({
            as_of: today,
            primary_domains: [],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}`) {
          return jsonResponse({
            date: today,
            notes: null,
            domains: [],
          } satisfies DayDetailResponse);
        }
        if (url.startsWith("/api/domains")) {
          return jsonResponse([]);
        }
        throw new Error(`Unexpected fetch: ${url}`);
      })
    );

    renderTodayApp(["/"]);

    expect(await screen.findByRole("heading", { name: "Manage Domains" })).toBeInTheDocument();
  });

  it("displays streak, weekly misses/MVDs, remaining Weekly MVD Limit, warning banners, progress, MVD pills, status badge, and saved mvd_reason", async () => {
    const today = getLocalToday();
    const dashboard: DashboardResponse = {
      as_of: today,
      primary_domains: [
        makeDashboardItem({
          domain_id: 1,
          domain_name: "Coding",
          minimum: 3,
          graded_today: false,
          today_status: null,
          analytics: makeAnalytics({
            domain_id: 1,
            current_streak: 7,
            weekly_misses: 2,
            weekly_mvd: 1,
            remaining_mvd_this_week: 1,
            window_reset: true,
            consecutive_mvd_warning: true,
          }),
        }),
      ],
      secondary_domains: [
        makeDashboardItem({
          domain_id: 2,
          domain_name: "Fitness",
          is_primary: false,
          minimum: 2,
          graded_today: true,
          today_status: "MVD",
          today_mvd_reason: "Recovering from knee soreness",
          analytics: makeAnalytics({
            domain_id: 2,
            current_streak: 3,
            weekly_misses: 0,
            weekly_mvd: 2,
            remaining_mvd_this_week: 0,
            window_reset: false,
            consecutive_mvd_warning: false,
            graded_today: true,
          }),
        }),
      ],
    };

    const dayDetail: DayDetailResponse = {
      date: today,
      notes: null,
      domains: [
        makeDayDomain({
          domain_id: 1,
          domain_name: "Coding",
          minimum: 3,
          result: null,
          tasks: [
            makeTask({ task_id: 10, description: "Solve 1 problem", is_mvd: true, completed: true }),
            makeTask({ task_id: 11, description: "Review PRs", is_mvd: false, completed: true }),
            makeTask({ task_id: 12, description: "Write docs", is_mvd: false, completed: false }),
          ],
        }),
        makeDayDomain({
          domain_id: 2,
          domain_name: "Fitness",
          is_primary: false,
          minimum: 2,
          result: {
            domain_id: 2,
            user_id: 1,
            date: today,
            status: "MVD",
            mvd_reason: "Recovering from knee soreness",
          },
          tasks: [
            makeTask({ task_id: 20, description: "Stretch 10m", is_mvd: true, completed: true }),
            makeTask({ task_id: 21, description: "Run 5k", is_mvd: false, completed: false }),
          ],
        }),
      ],
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}`) return jsonResponse(dashboard);
        if (url === `/api/days/${today}`) return jsonResponse(dayDetail);
        throw new Error(`Unexpected fetch: ${url}`);
      })
    );

    renderTodayApp(["/"]);

    const codingHeading = await screen.findByRole("heading", { name: "Coding" });
    const codingCard = codingHeading.closest("article")!;
    expect(within(codingCard).getByText("Ungraded")).toBeInTheDocument();
    expect(within(codingCard).getByText(/streak:\s*7/i)).toBeInTheDocument();
    expect(within(codingCard).getByText(/weekly misses:\s*2/i)).toBeInTheDocument();
    expect(within(codingCard).getByText(/weekly mvds:\s*1/i)).toBeInTheDocument();
    expect(within(codingCard).getByText(/mvd left:\s*1\s*\/\s*2/i)).toBeInTheDocument();
    expect(within(codingCard).getByText(/2 \/ 3 tasks — 1 more for WIN/i)).toBeInTheDocument();

    // High-contrast warning banners
    const alerts = within(codingCard).getAllByRole("alert");
    expect(alerts.some((el) => /window reset/i.test(el.textContent ?? ""))).toBe(true);
    expect(alerts.some((el) => /consecutive mvd/i.test(el.textContent ?? ""))).toBe(true);

    // MVD task pill on MVD task only
    const mvdTaskRow = within(codingCard).getByText("Solve 1 problem").closest("li")!;
    const normalTaskRow = within(codingCard).getByText("Review PRs").closest("li")!;
    expect(within(mvdTaskRow).getByText("MVD")).toBeInTheDocument();
    expect(within(normalTaskRow).queryByText("MVD")).not.toBeInTheDocument();

    // Graded MVD domain shows MVD status badge and saved mvd_reason
    const fitnessHeading = screen.getByRole("heading", { name: "Fitness" });
    const fitnessCard = fitnessHeading.closest("article")!;
    expect(within(fitnessHeading.parentElement!).getByText("MVD")).toBeInTheDocument();
    expect(within(fitnessCard).getByText(/recovering from knee soreness/i)).toBeInTheDocument();
    expect(within(fitnessCard).getByText(/mvd left:\s*0\s*\/\s*2/i)).toBeInTheDocument();
  });

  it("toggles DailyLog optimistically, preserves existing feedback, and rolls back cleanly with error banner on failure", async () => {
    const user = userEvent.setup();
    const today = getLocalToday();
    const putPayloads: Array<{ url: string; body: unknown }> = [];

    let resolveFirstPut!: (response: Response) => void;
    let putCount = 0;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}`) {
          return jsonResponse({
            as_of: today,
            primary_domains: [makeDashboardItem({ domain_id: 1, domain_name: "Coding", minimum: 2 })],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}`) {
          return jsonResponse({
            date: today,
            notes: null,
            domains: [
              makeDayDomain({
                domain_id: 1,
                domain_name: "Coding",
                minimum: 2,
                tasks: [
                  makeTask({
                    task_id: 10,
                    description: "Solve 1 problem",
                    completed: false,
                    feedback: "Existing note",
                  }),
                  makeTask({
                    task_id: 11,
                    description: "Review PRs",
                    completed: false,
                    feedback: null,
                  }),
                ],
              }),
            ],
          } satisfies DayDetailResponse);
        }
        if (method === "PUT" && url.startsWith("/api/tasks/")) {
          putCount += 1;
          const body = JSON.parse(String(init?.body ?? "{}"));
          putPayloads.push({ url, body });
          if (putCount === 1) {
            return new Promise<Response>((resolve) => {
              resolveFirstPut = resolve;
            });
          }
          return jsonResponse(
            { code: "TASK_INACTIVE", detail: "Inactive task cannot be logged." },
            409
          );
        }
        throw new Error(`Unexpected fetch: ${method} ${url}`);
      })
    );

    renderTodayApp(["/"]);

    const solveCheckbox = await screen.findByRole("checkbox", { name: "Solve 1 problem" });
    const reviewCheckbox = screen.getByRole("checkbox", { name: "Review PRs" });
    expect(solveCheckbox).not.toBeChecked();
    expect(screen.getByText(/0 \/ 2 tasks — 2 more for WIN/i)).toBeInTheDocument();

    // First toggle: optimistic update happens immediately before PUT resolves
    await user.click(solveCheckbox);
    expect(solveCheckbox).toBeChecked();
    expect(screen.getByText(/1 \/ 2 tasks — 1 more for WIN/i)).toBeInTheDocument();
    expect(putPayloads[0]).toEqual({
      url: `/api/tasks/10/logs/${today}`,
      body: { completed: true, feedback: "Existing note" },
    });

    resolveFirstPut(
      jsonResponse({
        task_id: 10,
        user_id: 1,
        date: today,
        completed: true,
        feedback: "Existing note",
      })
    );

    // Second toggle fails with 409 -> rolls back checkbox & progress and shows error banner
    await user.click(reviewCheckbox);
    expect(await screen.findByRole("alert")).toHaveTextContent("Inactive task cannot be logged.");
    expect(reviewCheckbox).not.toBeChecked();
    expect(screen.getByText(/1 \/ 2 tasks — 1 more for WIN/i)).toBeInTheDocument();
  });

  it("opens inline collapsible task note editor and saves DailyLog.feedback preserving completed state", async () => {
    const user = userEvent.setup();
    const today = getLocalToday();
    const putPayloads: Array<{ url: string; body: unknown }> = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}`) {
          return jsonResponse({
            as_of: today,
            primary_domains: [makeDashboardItem({ domain_id: 1, domain_name: "Coding", minimum: 1 })],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}`) {
          return jsonResponse({
            date: today,
            notes: null,
            domains: [
              makeDayDomain({
                domain_id: 1,
                domain_name: "Coding",
                minimum: 1,
                tasks: [
                  makeTask({
                    task_id: 10,
                    description: "Solve 1 problem",
                    completed: true,
                    feedback: null,
                  }),
                ],
              }),
            ],
          } satisfies DayDetailResponse);
        }
        if (method === "PUT" && url === `/api/tasks/10/logs/${today}`) {
          const body = JSON.parse(String(init?.body ?? "{}")) as {
            completed: boolean;
            feedback: string | null;
          };
          putPayloads.push({ url, body });
          return jsonResponse({
            task_id: 10,
            user_id: 1,
            date: today,
            completed: body.completed,
            feedback: body.feedback,
          });
        }
        throw new Error(`Unexpected fetch: ${method} ${url}`);
      })
    );

    renderTodayApp(["/"]);

    const taskRow = (await screen.findByText("Solve 1 problem")).closest("li")!;
    const noteToggle = within(taskRow).getByRole("button", { name: /note/i });
    await user.click(noteToggle);

    const feedbackInput = within(taskRow).getByLabelText(/task note/i);
    await user.type(feedbackInput, "Finished dynamic programming problem");
    await user.click(within(taskRow).getByRole("button", { name: /save note/i }));

    expect(
      await within(taskRow).findByText("Finished dynamic programming problem")
    ).toBeInTheDocument();
    expect(putPayloads).toEqual([
      {
        url: `/api/tasks/10/logs/${today}`,
        body: { completed: true, feedback: "Finished dynamic programming problem" },
      },
    ]);
  });

  it("grades in Normal mode, tracks post-grade checkbox changes with stale-grade reminder, and invalidates dashboard & day caches on re-grade", async () => {
    const user = userEvent.setup();
    const today = getLocalToday();
    let currentStatus: "WIN" | "LOSS" | "MVD" | null = null;
    let currentStreak = 4;
    let taskCompleted = true;
    const gradeRequests: unknown[] = [];
    let dashboardFetches = 0;
    let dayFetches = 0;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}` && method === "GET") {
          dashboardFetches += 1;
          return jsonResponse({
            as_of: today,
            primary_domains: [
              makeDashboardItem({
                domain_id: 1,
                domain_name: "Coding",
                minimum: 1,
                graded_today: currentStatus !== null,
                today_status: currentStatus,
                analytics: makeAnalytics({
                  domain_id: 1,
                  current_streak: currentStreak,
                  graded_today: currentStatus !== null,
                }),
              }),
            ],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}` && method === "GET") {
          dayFetches += 1;
          return jsonResponse({
            date: today,
            notes: null,
            domains: [
              makeDayDomain({
                domain_id: 1,
                domain_name: "Coding",
                minimum: 1,
                result: currentStatus
                  ? {
                      domain_id: 1,
                      user_id: 1,
                      date: today,
                      status: currentStatus,
                      mvd_reason: null,
                    }
                  : null,
                tasks: [
                  makeTask({
                    task_id: 10,
                    description: "Solve 1 problem",
                    completed: taskCompleted,
                  }),
                ],
              }),
            ],
          } satisfies DayDetailResponse);
        }
        if (url === `/api/tasks/10/logs/${today}` && method === "PUT") {
          const body = JSON.parse(String(init?.body ?? "{}")) as { completed: boolean };
          taskCompleted = body.completed;
          return jsonResponse({
            task_id: 10,
            user_id: 1,
            date: today,
            completed: taskCompleted,
            feedback: null,
          });
        }
        if (url === `/api/days/${today}/domains/1/result` && method === "PUT") {
          const body = JSON.parse(String(init?.body ?? "{}"));
          gradeRequests.push(body);
          currentStatus = taskCompleted ? "WIN" : "LOSS";
          currentStreak = taskCompleted ? 5 : 4;
          return jsonResponse({
            domain_id: 1,
            user_id: 1,
            date: today,
            status: currentStatus,
            mvd_reason: null,
          });
        }
        throw new Error(`Unexpected fetch: ${method} ${url}`);
      })
    );

    renderTodayApp(["/"]);

    const card = (await screen.findByRole("heading", { name: "Coding" })).closest("article")!;
    expect(within(card).getByText("Ungraded")).toBeInTheDocument();

    // Grade in Normal mode
    await user.click(within(card).getByRole("button", { name: /^grade$/i }));
    expect(await within(card).findByText("WIN")).toBeInTheDocument();
    expect(within(card).getByText(/streak:\s*5/i)).toBeInTheDocument();
    expect(gradeRequests[0]).toEqual({ mvd_status: false, mvd_reason: null });
    expect(dashboardFetches).toBeGreaterThanOrEqual(2);
    expect(dayFetches).toBeGreaterThanOrEqual(2);

    // Toggle checkbox after grading -> stale-grade reminder appears, status badge stays WIN
    const checkbox = within(card).getByRole("checkbox", { name: "Solve 1 problem" });
    await user.click(checkbox);
    expect(
      await within(card).findByText(/logs changed since last grade — re-grade to update/i)
    ).toBeInTheDocument();
    expect(within(card).getByText("WIN")).toBeInTheDocument();

    // Re-grade updates status to LOSS and clears stale reminder
    await user.click(within(card).getByRole("button", { name: /^re-grade$/i }));
    expect(await within(card).findByText("LOSS")).toBeInTheDocument();
    expect(
      within(card).queryByText(/logs changed since last grade — re-grade to update/i)
    ).not.toBeInTheDocument();
  });

  it("opens MVD panel, highlights consecutive_mvd_warning, requires non-empty mvd_reason, and submits MVD grade", async () => {
    const user = userEvent.setup();
    const today = getLocalToday();
    let result: { status: "MVD"; mvd_reason: string } | null = null;
    const gradeRequests: unknown[] = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}` && method === "GET") {
          return jsonResponse({
            as_of: today,
            primary_domains: [
              makeDashboardItem({
                domain_id: 1,
                domain_name: "Studying",
                minimum: 3,
                graded_today: result !== null,
                today_status: result?.status ?? null,
                today_mvd_reason: result?.mvd_reason ?? null,
                analytics: makeAnalytics({
                  domain_id: 1,
                  consecutive_mvd_warning: true,
                  remaining_mvd_this_week: 1,
                }),
              }),
            ],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}` && method === "GET") {
          return jsonResponse({
            date: today,
            notes: null,
            domains: [
              makeDayDomain({
                domain_id: 1,
                domain_name: "Studying",
                minimum: 3,
                result: result
                  ? {
                      domain_id: 1,
                      user_id: 1,
                      date: today,
                      status: result.status,
                      mvd_reason: result.mvd_reason,
                    }
                  : null,
                tasks: [makeTask({ task_id: 10, description: "Review flashcards", is_mvd: true, completed: true })],
              }),
            ],
          } satisfies DayDetailResponse);
        }
        if (url === `/api/days/${today}/domains/1/result` && method === "PUT") {
          const body = JSON.parse(String(init?.body ?? "{}")) as {
            mvd_status: boolean;
            mvd_reason: string;
          };
          gradeRequests.push(body);
          result = { status: "MVD", mvd_reason: body.mvd_reason };
          return jsonResponse({
            domain_id: 1,
            user_id: 1,
            date: today,
            status: "MVD",
            mvd_reason: body.mvd_reason,
          });
        }
        throw new Error(`Unexpected fetch: ${method} ${url}`);
      })
    );

    renderTodayApp(["/"]);

    const card = (await screen.findByRole("heading", { name: "Studying" })).closest("article")!;
    await user.click(within(card).getByRole("button", { name: /use mvd/i }));

    const mvdPanel = within(card).getByRole("region", { name: /mvd mode/i });
    expect(within(mvdPanel).getByRole("alert")).toHaveTextContent(/3rd consecutive mvd/i);

    // Submitting empty reason shows validation error without firing PUT
    await user.click(within(mvdPanel).getByRole("button", { name: /confirm mvd/i }));
    expect(within(mvdPanel).getByText(/mvd reason is required/i)).toBeInTheDocument();
    expect(gradeRequests).toHaveLength(0);

    await user.type(within(mvdPanel).getByLabelText(/mvd reason/i), "Travel day");
    await user.click(within(mvdPanel).getByRole("button", { name: /confirm mvd/i }));

    expect(await within(card).findByText(/travel day/i)).toBeInTheDocument();
    expect(gradeRequests).toEqual([{ mvd_status: true, mvd_reason: "Travel day" }]);
  });

  it("disables MVD with explicit explanation when weekly limit is exhausted (non-MVD day) or no active MVD tasks exist, but allows re-grading existing MVD day", async () => {
    const today = getLocalToday();
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}`) {
          return jsonResponse({
            as_of: today,
            primary_domains: [
              makeDashboardItem({
                domain_id: 1,
                domain_name: "Exhausted Domain",
                analytics: makeAnalytics({ domain_id: 1, remaining_mvd_this_week: 0 }),
              }),
              makeDashboardItem({
                domain_id: 2,
                domain_name: "No MVD Tasks Domain",
                analytics: makeAnalytics({ domain_id: 2, remaining_mvd_this_week: 2 }),
              }),
              makeDashboardItem({
                domain_id: 3,
                domain_name: "Existing MVD Day",
                graded_today: true,
                today_status: "MVD",
                today_mvd_reason: "Earlier reason",
                analytics: makeAnalytics({ domain_id: 3, remaining_mvd_this_week: 0 }),
              }),
            ],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}`) {
          return jsonResponse({
            date: today,
            notes: null,
            domains: [
              makeDayDomain({
                domain_id: 1,
                domain_name: "Exhausted Domain",
                result: null,
                tasks: [makeTask({ task_id: 10, is_mvd: true })],
              }),
              makeDayDomain({
                domain_id: 2,
                domain_name: "No MVD Tasks Domain",
                result: null,
                tasks: [makeTask({ task_id: 20, is_mvd: false })],
              }),
              makeDayDomain({
                domain_id: 3,
                domain_name: "Existing MVD Day",
                result: {
                  domain_id: 3,
                  user_id: 1,
                  date: today,
                  status: "MVD",
                  mvd_reason: "Earlier reason",
                },
                tasks: [makeTask({ task_id: 30, is_mvd: true, completed: true })],
              }),
            ],
          } satisfies DayDetailResponse);
        }
        throw new Error(`Unexpected fetch: ${url}`);
      })
    );

    renderTodayApp(["/"]);

    const exhaustedCard = (
      await screen.findByRole("heading", { name: "Exhausted Domain" })
    ).closest("article")!;
    expect(within(exhaustedCard).getByRole("button", { name: /use mvd/i })).toBeDisabled();
    expect(within(exhaustedCard).getByText(/weekly mvd limit reached/i)).toBeInTheDocument();

    const noMvdCard = screen.getByRole("heading", { name: "No MVD Tasks Domain" }).closest("article")!;
    expect(within(noMvdCard).getByRole("button", { name: /use mvd/i })).toBeDisabled();
    expect(within(noMvdCard).getByText(/no active mvd tasks/i)).toBeInTheDocument();

    const existingMvdCard = screen.getByRole("heading", { name: "Existing MVD Day" }).closest("article")!;
    expect(within(existingMvdCard).getByRole("button", { name: /edit mvd/i })).toBeEnabled();
    expect(within(existingMvdCard).getByRole("button", { name: /re-grade \(normal\)/i })).toBeEnabled();
  });

  it("surfaces backend 422 MVD rejections and 409 conflicts clearly without silently falling back to normal grading", async () => {
    const user = userEvent.setup();
    const today = getLocalToday();
    const gradeRequests: unknown[] = [];

    const errorResponses: Array<{ status: number; code: string; detail: string }> = [
      {
        status: 422,
        code: "MVD_WEEKLY_LIMIT_EXHAUSTED",
        detail: "Weekly MVD limit (2 per week) reached for this domain.",
      },
      {
        status: 422,
        code: "MVD_REASON_REQUIRED",
        detail: "MVD reason is required when mvd_status is true.",
      },
      {
        status: 422,
        code: "NO_ACTIVE_MVD_TASKS",
        detail: "Domain has no active MVD tasks.",
      },
      {
        status: 422,
        code: "FUTURE_DATE_NOT_ALLOWED",
        detail: "Cannot grade a future date.",
      },
      {
        status: 409,
        code: "CONCURRENT_MODIFICATION",
        detail: "Domain result was modified concurrently. Please retry.",
      },
    ];
    let errorIndex = 0;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}`) {
          return jsonResponse({
            as_of: today,
            primary_domains: [makeDashboardItem({ domain_id: 1, domain_name: "Coding" })],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}`) {
          return jsonResponse({
            date: today,
            notes: null,
            domains: [
              makeDayDomain({
                domain_id: 1,
                domain_name: "Coding",
                tasks: [makeTask({ task_id: 10, is_mvd: true, completed: true })],
              }),
            ],
          } satisfies DayDetailResponse);
        }
        if (url === `/api/days/${today}/domains/1/result` && method === "PUT") {
          gradeRequests.push(JSON.parse(String(init?.body ?? "{}")));
          const err = errorResponses[errorIndex++];
          return jsonResponse({ code: err.code, detail: err.detail }, err.status);
        }
        throw new Error(`Unexpected fetch: ${method} ${url}`);
      })
    );

    renderTodayApp(["/"]);

    const card = (await screen.findByRole("heading", { name: "Coding" })).closest("article")!;
    await user.click(within(card).getByRole("button", { name: /use mvd/i }));
    const mvdPanel = within(card).getByRole("region", { name: /mvd mode/i });
    await user.type(within(mvdPanel).getByLabelText(/mvd reason/i), "Sick day");

    for (const expected of errorResponses) {
      await user.click(within(mvdPanel).getByRole("button", { name: /confirm mvd/i }));
      expect(await within(card).findByRole("alert")).toHaveTextContent(expected.detail);
    }

    // Must never silently fall back to mvd_status: false
    expect(gradeRequests).toHaveLength(errorResponses.length);
    for (const req of gradeRequests) {
      expect(req).toEqual({ mvd_status: true, mvd_reason: "Sick day" });
    }
  });

  it("shows the error banner without misleading empty-task Domain cards when /days/<today> fails", async () => {
    const today = getLocalToday();
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}`) {
          return jsonResponse({
            as_of: today,
            primary_domains: [makeDashboardItem({ domain_id: 1, domain_name: "Coding" })],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}`) {
          return jsonResponse(
            { code: "UNKNOWN_ERROR", detail: "Failed to load day details from server." },
            500
          );
        }
        throw new Error(`Unexpected fetch: ${url}`);
      })
    );

    renderTodayApp(["/"]);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Failed to load day details from server."
    );
    expect(screen.queryByRole("heading", { name: "Coding" })).not.toBeInTheDocument();
    expect(screen.queryByText(/no tasks configured for this domain yet/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^grade$/i })).not.toBeInTheDocument();
  });

  it("shows MVD readiness indicator, warns on incomplete MVD tasks, surfaces LOSS notice when MVD evaluates to LOSS, and labels MVD day buttons clearly", async () => {
    const user = userEvent.setup();
    const today = getLocalToday();
    let result: { status: "WIN" | "LOSS" | "MVD"; mvd_reason: string | null } | null = null;
    let mvdCompleted = false;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}` && method === "GET") {
          return jsonResponse({
            as_of: today,
            primary_domains: [
              makeDashboardItem({
                domain_id: 1,
                domain_name: "Studying",
                minimum: 2,
                graded_today: result !== null,
                today_status: result?.status ?? null,
                today_mvd_reason: result?.mvd_reason ?? null,
              }),
            ],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}` && method === "GET") {
          return jsonResponse({
            date: today,
            notes: null,
            domains: [
              makeDayDomain({
                domain_id: 1,
                domain_name: "Studying",
                minimum: 2,
                result: result
                  ? {
                      domain_id: 1,
                      user_id: 1,
                      date: today,
                      status: result.status,
                      mvd_reason: result.mvd_reason,
                    }
                  : null,
                tasks: [
                  makeTask({
                    task_id: 10,
                    description: "Review flashcards",
                    is_mvd: true,
                    completed: mvdCompleted,
                  }),
                ],
              }),
            ],
          } satisfies DayDetailResponse);
        }
        if (url === `/api/tasks/10/logs/${today}` && method === "PUT") {
          const body = JSON.parse(String(init?.body ?? "{}")) as { completed: boolean };
          mvdCompleted = body.completed;
          return jsonResponse({
            task_id: 10,
            user_id: 1,
            date: today,
            completed: mvdCompleted,
            feedback: null,
          });
        }
        if (url === `/api/days/${today}/domains/1/result` && method === "PUT") {
          const body = JSON.parse(String(init?.body ?? "{}")) as {
            mvd_status: boolean;
            mvd_reason: string | null;
          };
          if (body.mvd_status && !mvdCompleted) {
            result = { status: "LOSS", mvd_reason: null };
          } else if (body.mvd_status && mvdCompleted) {
            result = { status: "MVD", mvd_reason: body.mvd_reason };
          }
          return jsonResponse({
            domain_id: 1,
            user_id: 1,
            date: today,
            status: result!.status,
            mvd_reason: result!.mvd_reason,
          });
        }
        throw new Error(`Unexpected fetch: ${method} ${url}`);
      })
    );

    renderTodayApp(["/"]);

    const card = (await screen.findByRole("heading", { name: "Studying" })).closest("article")!;
    await user.click(within(card).getByRole("button", { name: /use mvd/i }));

    // Incomplete MVD tasks warning inside panel
    const mvdPanel = within(card).getByRole("region", { name: /mvd mode/i });
    expect(within(mvdPanel).getByText(/0 \/ 1 mvd tasks checked — submitting mvd now will grade this day as loss/i)).toBeInTheDocument();

    // Submit MVD anyway -> backend returns LOSS -> explicit card warning banner appears
    await user.type(within(mvdPanel).getByLabelText(/mvd reason/i), "Exhausted");
    await user.click(within(mvdPanel).getByRole("button", { name: /confirm mvd/i }));
    expect(await within(card).findByText(/mvd evaluated to loss/i)).toBeInTheDocument();

    // Check the MVD task -> reopen MVD panel -> shows emerald readiness message
    await user.click(within(card).getByRole("checkbox", { name: "Review flashcards" }));
    await user.click(within(card).getByRole("button", { name: /use mvd/i }));
    const readyPanel = within(card).getByRole("region", { name: /mvd mode/i });
    expect(
      within(readyPanel).getByText(/1 \/ 1 mvd tasks checked — ready for mvd/i)
    ).toBeInTheDocument();

    // Submit MVD -> now MVD status -> buttons labeled "Re-grade (Normal)" and "Edit MVD"
    await user.type(within(readyPanel).getByLabelText(/mvd reason/i), "Tired but did flashcards");
    await user.click(within(readyPanel).getByRole("button", { name: /confirm mvd/i }));

    expect(await within(card).findByRole("button", { name: /re-grade \(normal\)/i })).toBeInTheDocument();
    expect(within(card).getByRole("button", { name: /edit mvd/i })).toBeInTheDocument();
  });

  it("supports quick + Add Task directly on Today, sending active_from: today and refreshing tasks", async () => {
    const user = userEvent.setup();
    const today = getLocalToday();
    let tasks: DayTaskView[] = [
      makeTask({ task_id: 10, description: "Solve 1 problem", is_mvd: true, completed: false }),
    ];
    let createdPayload: Record<string, unknown> | null = null;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url === "/api/auth/me") return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        if (url === `/api/dashboard?as_of=${today}` && method === "GET") {
          return jsonResponse({
            as_of: today,
            primary_domains: [makeDashboardItem({ domain_id: 1, domain_name: "Coding" })],
            secondary_domains: [],
          } satisfies DashboardResponse);
        }
        if (url === `/api/days/${today}` && method === "GET") {
          return jsonResponse({
            date: today,
            notes: null,
            domains: [makeDayDomain({ domain_id: 1, domain_name: "Coding", tasks })],
          } satisfies DayDetailResponse);
        }
        if (url === "/api/domains/1/tasks" && method === "POST") {
          const body = JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>;
          createdPayload = body;
          tasks = [
            ...tasks,
            makeTask({
              task_id: 11,
              description: String(body.description),
              is_mvd: Boolean(body.is_mvd),
              completed: null,
            }),
          ];
          return jsonResponse(
            {
              task_id: 11,
              description: String(body.description),
              is_mvd: Boolean(body.is_mvd),
              is_active: true,
              active_from: String(body.active_from),
              created_at: `${today}T09:00:00Z`,
              domain_id: 1,
              user_id: 1,
            },
            201
          );
        }
        throw new Error(`Unexpected fetch: ${method} ${url}`);
      })
    );

    renderTodayApp(["/"]);

    const card = (await screen.findByRole("heading", { name: "Coding" })).closest("article")!;
    await user.click(within(card).getByRole("button", { name: /add task/i }));

    const dialog = await screen.findByRole("dialog", { name: /new task/i });
    await user.type(within(dialog).getByLabelText(/task description/i), "Refactor API client");
    await user.click(within(dialog).getByRole("button", { name: /create task/i }));

    expect(await within(card).findByText("Refactor API client")).toBeInTheDocument();
    expect(createdPayload).toEqual({
      description: "Refactor API client",
      is_mvd: false,
      is_recurring: true,
      active_from: today,
    });
  });
});
