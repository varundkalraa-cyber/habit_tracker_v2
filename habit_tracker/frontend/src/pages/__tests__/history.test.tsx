import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, createQueryClient } from "../../App";
import { ONBOARDING_SEEN_STORAGE_KEY } from "../../components/onboarding/OnboardingModal";
import type {
  DailyLogResponse,
  DayDetailResponse,
  DayDomainView,
  DayTaskView,
  DomainResultResponse,
} from "../../api/types";
import { AuthProvider } from "../../context/AuthContext";
import { createMockSupabaseAuth, makeMockSession } from "../../test/supabaseMock";
import { ThemeProvider } from "../../context/ThemeContext";
import { getLocalToday, shiftLocalDate } from "../../utils/date";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function renderHistoryApp(initialEntries: string[] = ["/history"]) {
  window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
  const queryClient = createQueryClient();
  const authClient = createMockSupabaseAuth(makeMockSession("valid-history-token"));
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

describe("History View", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("caps date navigation and date-picker selection at browser-local today and redirects future route dates", async () => {
    const user = userEvent.setup();
    const today = getLocalToday();
    const yesterday = shiftLocalDate(today, -1);
    const tomorrow = shiftLocalDate(today, 1);
    const requestedDates: string[] = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        const dayMatch = url.match(/\/days\/(\d{4}-\d{2}-\d{2})$/);
        if (dayMatch) {
          const date = dayMatch[1];
          requestedDates.push(date);
          const payload: DayDetailResponse = {
            date,
            notes: `Notes for ${date}`,
            domains: [],
          };
          return jsonResponse(payload);
        }
        return jsonResponse({ detail: "Not found" }, 404);
      })
    );

    renderHistoryApp([`/history/${tomorrow}`]);

    // Redirects future route param to today and renders History heading
    await screen.findByRole("heading", { name: "History" });
    const dateInput = await screen.findByLabelText(/select date/i);
    expect(dateInput).toHaveValue(today);
    expect(dateInput).toHaveAttribute("max", today);
    expect(requestedDates).not.toContain(tomorrow);
    expect(requestedDates).toContain(today);

    const nextButton = screen.getByRole("button", { name: /next day/i });
    expect(nextButton).toBeDisabled();

    // Navigate to previous day
    await user.click(screen.getByRole("button", { name: /previous day/i }));
    expect(await screen.findByDisplayValue(yesterday)).toBeInTheDocument();
    expect(requestedDates).toContain(yesterday);
    expect(screen.getByRole("button", { name: /next day/i })).toBeEnabled();

    // Picking a future date via date picker stays capped at today
    fireEvent.change(dateInput, { target: { value: tomorrow } });
    expect(await screen.findByDisplayValue(today)).toBeInTheDocument();
    expect(requestedDates).not.toContain(tomorrow);
  });

  it("supports editing Day.notes, backfilling active Tasks, and re-grading active Domains on past Days", async () => {
    const user = userEvent.setup();
    const pastDate = shiftLocalDate(getLocalToday(), -2);
    let currentNotes: string | null = "Initial past note";
    let taskCompleted = false;
    let currentResult: DomainResultResponse | null = {
      domain_id: 1,
      user_id: 1,
      date: pastDate,
      status: "LOSS",
      mvd_reason: null,
    };

    const notePayloads: unknown[] = [];
    const logPayloads: unknown[] = [];
    const gradePayloads: unknown[] = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.endsWith(`/days/${pastDate}`) && method === "GET") {
          const payload: DayDetailResponse = {
            date: pastDate,
            notes: currentNotes,
            domains: [
              {
                domain_id: 1,
                domain_name: "Coding",
                description: "Daily engineering",
                is_primary: true,
                minimum: 1,
                is_active: true,
                result: currentResult,
                tasks: [
                  {
                    task_id: 10,
                    description: "Ship PR",
                    is_mvd: true,
                    is_active: true,
                    completed: taskCompleted,
                    feedback: null,
                  },
                ],
              },
            ],
          };
          return jsonResponse(payload);
        }
        if (url.endsWith(`/days/${pastDate}`) && method === "PUT") {
          const body = JSON.parse(String(init?.body ?? "{}")) as { notes: string | null };
          notePayloads.push(body);
          currentNotes = body.notes;
          return jsonResponse({
            user_id: 1,
            date: pastDate,
            notes: currentNotes,
            created_at: "2026-03-01T10:00:00Z",
          });
        }
        if (url.endsWith(`/tasks/10/logs/${pastDate}`) && method === "PUT") {
          const body = JSON.parse(String(init?.body ?? "{}")) as {
            completed: boolean;
            feedback: string | null;
          };
          logPayloads.push(body);
          taskCompleted = body.completed;
          const response: DailyLogResponse = {
            task_id: 10,
            user_id: 1,
            date: pastDate,
            completed: body.completed,
            feedback: body.feedback,
          };
          return jsonResponse(response);
        }
        if (url.endsWith(`/days/${pastDate}/domains/1/result`) && method === "PUT") {
          const body = JSON.parse(String(init?.body ?? "{}")) as {
            mvd_status: boolean;
            mvd_reason: string | null;
          };
          gradePayloads.push(body);
          currentResult = {
            domain_id: 1,
            user_id: 1,
            date: pastDate,
            status: "WIN",
            mvd_reason: null,
          };
          return jsonResponse(currentResult);
        }
        return jsonResponse({ detail: "Not found" }, 404);
      })
    );

    renderHistoryApp([`/history/${pastDate}`]);

    const notesInput = await screen.findByDisplayValue("Initial past note");
    expect(notesInput).toBe(screen.getByLabelText(/day notes/i));

    await user.clear(notesInput);
    await user.type(notesInput, "Backfilled after travel");
    await user.click(screen.getByRole("button", { name: /save notes/i }));

    expect(await screen.findByText(/notes saved/i)).toBeInTheDocument();
    expect(notePayloads).toEqual([{ notes: "Backfilled after travel" }]);

    // Toggle active task checkbox to backfill completion
    const codingCard = screen.getByRole("heading", { name: "Coding" }).closest("article")!;
    const checkbox = within(codingCard).getByRole("checkbox", { name: "Ship PR" });
    expect(checkbox).not.toBeChecked();

    await user.click(checkbox);
    expect(checkbox).toBeChecked();
    expect(logPayloads).toEqual([{ completed: true, feedback: null }]);
    expect(
      within(codingCard).getByText(/logs changed since last grade/i)
    ).toBeInTheDocument();

    // Re-grade the past day to WIN
    await user.click(within(codingCard).getByRole("button", { name: "Re-grade" }));
    expect(await within(codingCard).findByText("WIN")).toBeInTheDocument();
    expect(gradePayloads).toEqual([{ mvd_status: false, mvd_reason: null }]);
  });

  it("renders Archived Domains and Inactive Tasks strictly read-only with badges, recorded completion, feedback, status, and mvd_reason", async () => {
    const pastDate = shiftLocalDate(getLocalToday(), -3);

    const activeDomainWithInactiveTask: DayDomainView = {
      domain_id: 1,
      domain_name: "Fitness",
      description: "Strength and cardio",
      is_primary: true,
      minimum: 1,
      is_active: true,
      result: {
        domain_id: 1,
        user_id: 1,
        date: pastDate,
        status: "WIN",
        mvd_reason: null,
      },
      tasks: [
        {
          task_id: 21,
          description: "Old treadmill routine",
          is_mvd: false,
          is_active: false,
          completed: true,
          feedback: "Ran 5km before retiring this task",
        },
        {
          task_id: 22,
          description: "Lift weights",
          is_mvd: true,
          is_active: true,
          completed: true,
          feedback: null,
        },
      ],
    };

    const archivedDomain: DayDomainView = {
      domain_id: 2,
      domain_name: "Spanish",
      description: "Archived language study",
      is_primary: false,
      minimum: 1,
      is_active: false,
      result: {
        domain_id: 2,
        user_id: 1,
        date: pastDate,
        status: "MVD",
        mvd_reason: "Late flight, did flashcards only",
      },
      tasks: [
        {
          task_id: 31,
          description: "Anki flashcards",
          is_mvd: true,
          is_active: false,
          completed: true,
          feedback: "50 cards reviewed",
        },
        {
          task_id: 32,
          description: "Podcast listening",
          is_mvd: false,
          is_active: false,
          completed: false,
          feedback: null,
        },
      ],
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.endsWith(`/days/${pastDate}`)) {
          return jsonResponse({
            date: pastDate,
            notes: null,
            domains: [activeDomainWithInactiveTask, archivedDomain],
          } satisfies DayDetailResponse);
        }
        return jsonResponse({ detail: "Not found" }, 404);
      })
    );

    renderHistoryApp([`/history/${pastDate}`]);

    // Active domain with an Inactive Task
    const fitnessHeading = await screen.findByRole("heading", { name: "Fitness" });
    const fitnessCard = fitnessHeading.closest("article")!;
    const inactiveCheckbox = within(fitnessCard).getByRole("checkbox", {
      name: "Old treadmill routine",
    });
    expect(inactiveCheckbox).toBeDisabled();
    expect(inactiveCheckbox).toBeChecked();
    expect(within(fitnessCard).getByText("Inactive")).toBeInTheDocument();
    expect(within(fitnessCard).getByText("Ran 5km before retiring this task")).toBeInTheDocument();
    expect(
      within(fitnessCard).queryByRole("button", { name: /old treadmill routine/i })
    ).not.toBeInTheDocument();

    // Active task in same domain remains interactive
    expect(within(fitnessCard).getByRole("checkbox", { name: "Lift weights" })).toBeEnabled();

    // Archived Domain is completely read-only
    const spanishCard = screen.getByRole("heading", { name: "Spanish" }).closest("article")!;
    expect(within(spanishCard).getByText("Archived")).toBeInTheDocument();
    expect(within(spanishCard).getByText("Read-only")).toBeInTheDocument();
    expect(within(spanishCard).getAllByText("MVD").length).toBeGreaterThanOrEqual(1);
    expect(within(spanishCard).getByText(/Late flight, did flashcards only/)).toBeInTheDocument();
    expect(within(spanishCard).getByText("50 cards reviewed")).toBeInTheDocument();

    const archivedCheckbox = within(spanishCard).getByRole("checkbox", {
      name: "Anki flashcards",
    });
    expect(archivedCheckbox).toBeDisabled();
    expect(archivedCheckbox).toBeChecked();

    // Neutral recorded-activity summary instead of active-task "more for WIN" prompt
    expect(within(spanishCard).getByText("1 / 2 recorded tasks completed")).toBeInTheDocument();
    expect(within(spanishCard).queryByText(/more for win/i)).not.toBeInTheDocument();

    // No grading controls or note buttons on archived domain
    expect(
      within(spanishCard).queryByRole("button", { name: /grade|re-grade/i })
    ).not.toBeInTheDocument();
    expect(
      within(spanishCard).queryByRole("button", { name: /use mvd/i })
    ).not.toBeInTheDocument();
    expect(
      within(spanishCard).queryByRole("button", { name: /note/i })
    ).not.toBeInTheDocument();
    expect(
      within(spanishCard).queryByRole("button", { name: /add task/i })
    ).not.toBeInTheDocument();
  });

  it("supports quick + Add Task on a past History day, sending active_from set to the selected past date", async () => {
    const user = userEvent.setup();
    const pastDate = shiftLocalDate(getLocalToday(), -4);
    let createdPayload: Record<string, unknown> | null = null;
    let tasks: DayTaskView[] = [
      {
        task_id: 10,
        description: "Ship PR",
        is_mvd: true,
        is_active: true,
        completed: false,
        feedback: null,
      },
    ];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.endsWith(`/days/${pastDate}`) && method === "GET") {
          return jsonResponse({
            date: pastDate,
            notes: null,
            domains: [
              {
                domain_id: 1,
                domain_name: "Coding",
                description: "Daily engineering",
                is_primary: true,
                minimum: 1,
                is_active: true,
                result: null,
                tasks,
              },
            ],
          } satisfies DayDetailResponse);
        }
        if (url.endsWith("/domains/1/tasks") && method === "POST") {
          const body = JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>;
          createdPayload = body;
          tasks = [
            ...tasks,
            {
              task_id: 11,
              description: String(body.description),
              is_mvd: Boolean(body.is_mvd),
              is_active: true,
              completed: null,
              feedback: null,
            },
          ];
          return jsonResponse(
            {
              task_id: 11,
              description: String(body.description),
              is_mvd: Boolean(body.is_mvd),
              is_active: true,
              active_from: String(body.active_from),
              created_at: `${pastDate}T08:00:00Z`,
              domain_id: 1,
              user_id: 1,
            },
            201
          );
        }
        return jsonResponse({ detail: "Not found" }, 404);
      })
    );

    renderHistoryApp([`/history/${pastDate}`]);

    const codingCard = (await screen.findByRole("heading", { name: "Coding" })).closest("article")!;
    await user.click(within(codingCard).getByRole("button", { name: /add task/i }));

    const dialog = await screen.findByRole("dialog", { name: /new task/i });
    await user.type(within(dialog).getByLabelText(/task description/i), "Backfilled code review");
    await user.click(within(dialog).getByLabelText(/mvd task/i));
    await user.click(within(dialog).getByRole("button", { name: /create task/i }));

    expect(await within(codingCard).findByText("Backfilled code review")).toBeInTheDocument();
    expect(createdPayload).toEqual({
      description: "Backfilled code review",
      is_mvd: true,
      is_recurring: true,
      active_from: pastDate,
    });
  });
});
