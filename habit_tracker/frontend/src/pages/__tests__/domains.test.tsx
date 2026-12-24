import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, createQueryClient } from "../../App";
import type { DomainResponse, TaskResponse } from "../../api/types";
import { ONBOARDING_SEEN_STORAGE_KEY } from "../../components/onboarding/OnboardingModal";
import { AuthProvider } from "../../context/AuthContext";
import { createMockSupabaseAuth, makeMockSession } from "../../test/supabaseMock";
import { ThemeProvider } from "../../context/ThemeContext";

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
    description: "Daily engineering practice",
    is_primary: true,
    minimum: 2,
    is_active: true,
    created_at: "2026-01-01T00:00:00Z",
    user_id: 1,
    ...overrides,
  };
}

function makeTask(overrides: Partial<TaskResponse> = {}): TaskResponse {
  return {
    task_id: 10,
    description: "Solve 1 algorithm problem",
    is_mvd: true,
    is_active: true,
    created_at: "2026-01-01T00:00:00Z",
    domain_id: 1,
    user_id: 1,
    ...overrides,
  };
}

function renderDomainsApp(initialEntries: string[] = ["/domains"]) {
  window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
  const queryClient = createQueryClient();
  const authClient = createMockSupabaseAuth(makeMockSession("valid-domains-token"));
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

describe("Manage Domains & Tasks View", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("lists active Primary and Secondary Domains with daily minimum, toggles Include archived, and links to Domain Detail", async () => {
    const user = userEvent.setup();
    const activeDomains: DomainResponse[] = [
      makeDomain({
        domain_id: 1,
        domain_name: "Coding",
        description: "Ship code daily",
        is_primary: true,
        minimum: 3,
        is_active: true,
      }),
      makeDomain({
        domain_id: 2,
        domain_name: "Reading",
        description: null,
        is_primary: false,
        minimum: 1,
        is_active: true,
      }),
    ];
    const archivedDomain = makeDomain({
      domain_id: 3,
      domain_name: "Legacy Fitness",
      description: "Old gym plan",
      is_primary: true,
      minimum: 2,
      is_active: false,
    });

    const requestedUrls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        requestedUrls.push(url);
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.includes("/domains/1/analytics")) {
          return jsonResponse({
            domain_id: 1,
            current_streak: 4,
            misses: 1,
            misses_in_week: 0,
            mvd_in_week: 0,
            weekly_misses: 0,
            weekly_mvd: 0,
            window_reset: false,
            consecutive_mvd_warning: false,
            remaining_mvd_this_week: 2,
            graded_today: false,
            evaluation_cutoff: "2026-03-09",
          });
        }
        if (url.includes("/domains/1/results")) {
          return jsonResponse([]);
        }
        if (url.endsWith("/domains/1")) {
          return jsonResponse(activeDomains[0]);
        }
        if (url.includes("/domains?include_archived=true")) {
          return jsonResponse([...activeDomains, archivedDomain]);
        }
        if (url.includes("/domains")) {
          return jsonResponse(activeDomains);
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainsApp();

    expect(await screen.findByRole("heading", { name: "Manage Domains" })).toBeInTheDocument();

    const codingCard = (await screen.findByText("Coding")).closest("article");
    expect(codingCard).not.toBeNull();
    expect(within(codingCard!).getByText("Primary")).toBeInTheDocument();
    expect(within(codingCard!).getByText(/Minimum:\s*3/i)).toBeInTheDocument();
    expect(within(codingCard!).getByText("Ship code daily")).toBeInTheDocument();

    const readingCard = screen.getByText("Reading").closest("article");
    expect(readingCard).not.toBeNull();
    expect(within(readingCard!).getByText("Secondary")).toBeInTheDocument();
    expect(within(readingCard!).getByText(/Minimum:\s*1/i)).toBeInTheDocument();

    expect(screen.queryByText("Legacy Fitness")).not.toBeInTheDocument();

    // Toggle Include archived
    const includeArchivedToggle = screen.getByLabelText(/include archived/i);
    await user.click(includeArchivedToggle);

    const archivedCard = (await screen.findByText("Legacy Fitness")).closest("article");
    expect(archivedCard).not.toBeNull();
    expect(within(archivedCard!).getByText("Archived")).toBeInTheDocument();
    expect(within(archivedCard!).getByText(/Read-only/i)).toBeInTheDocument();
    expect(requestedUrls.some((u) => u.includes("/domains?include_archived=true"))).toBe(true);

    // Link to Domain Detail analytics route (/domains/1)
    const liveCodingCard = screen.getByText("Coding").closest("article");
    const analyticsLink = within(liveCodingCard!).getByRole("link", { name: /analytics/i });
    expect(analyticsLink).toHaveAttribute("href", "/domains/1");
    await user.click(analyticsLink);
    expect(await screen.findByRole("heading", { name: "Coding" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Domain Result History" })).toBeInTheDocument();
  });

  it("creates a Domain and edits an active Domain including clearing description to null, invalidating domains and dashboard caches", async () => {
    const user = userEvent.setup();
    let domains: DomainResponse[] = [
      makeDomain({
        domain_id: 1,
        domain_name: "Coding",
        description: "Initial description",
        is_primary: true,
        minimum: 2,
      }),
    ];
    let createdPayload: Record<string, unknown> | null = null;
    let patchedPayload: Record<string, unknown> | null = null;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.includes("/domains") && method === "GET") {
          return jsonResponse(domains);
        }
        if (url.endsWith("/domains") && method === "POST") {
          const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
          createdPayload = body;
          const created = makeDomain({
            domain_id: 2,
            domain_name: String(body.domain_name),
            description: (body.description as string | null) ?? null,
            is_primary: Boolean(body.is_primary),
            minimum: Number(body.minimum),
          });
          domains = [...domains, created];
          return jsonResponse(created, 201);
        }
        if (url.endsWith("/domains/1") && method === "PATCH") {
          const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
          patchedPayload = body;
          const updated = makeDomain({
            domain_id: 1,
            domain_name: (body.domain_name as string) ?? "Coding",
            description: "description" in body ? (body.description as string | null) : "Initial description",
            is_primary: "is_primary" in body ? Boolean(body.is_primary) : true,
            minimum: "minimum" in body ? Number(body.minimum) : 2,
          });
          domains = domains.map((d) => (d.domain_id === 1 ? updated : d));
          return jsonResponse(updated);
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    const { queryClient } = renderDomainsApp();
    await screen.findByText("Coding");

    // Seed a dashboard cache entry so we can verify invalidation
    queryClient.setQueryData(["dashboard", "2026-04-12"], { as_of: "2026-04-12", domains: [] });
    const invalidateSpy = vi.spyOn(queryClient, "invalidateQueries");

    // Create a new Domain
    await user.click(screen.getByRole("button", { name: /new domain/i }));
    const createDialog = await screen.findByRole("dialog", { name: /new domain/i });

    await user.type(within(createDialog).getByLabelText(/domain name/i), "Fitness");
    await user.type(within(createDialog).getByLabelText(/description/i), "Daily movement");
    const minInput = within(createDialog).getByLabelText(/daily minimum/i);
    await user.clear(minInput);
    await user.type(minInput, "3");
    await user.click(within(createDialog).getByLabelText(/primary domain/i));
    await user.click(within(createDialog).getByRole("button", { name: /create domain/i }));

    expect(await screen.findByText("Fitness")).toBeInTheDocument();
    expect(createdPayload).toEqual({
      domain_name: "Fitness",
      description: "Daily movement",
      is_primary: true,
      minimum: 3,
    });
    expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ["domains"] });
    expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ["dashboard"] });

    // Edit Coding and clear its description to null
    const codingCard = screen.getByText("Coding").closest("article");
    await user.click(within(codingCard!).getByRole("button", { name: /edit/i }));
    const editDialog = await screen.findByRole("dialog", { name: /edit domain/i });

    const editName = within(editDialog).getByLabelText(/domain name/i);
    await user.clear(editName);
    await user.type(editName, "Deep Coding");

    const editDesc = within(editDialog).getByLabelText(/description/i);
    await user.clear(editDesc);

    const editMin = within(editDialog).getByLabelText(/daily minimum/i);
    await user.clear(editMin);
    await user.type(editMin, "4");

    await user.click(within(editDialog).getByRole("button", { name: /save changes/i }));

    expect(await screen.findByText("Deep Coding")).toBeInTheDocument();
    expect(screen.queryByText("Initial description")).not.toBeInTheDocument();
    expect(patchedPayload).toEqual({
      domain_name: "Deep Coding",
      description: null,
      is_primary: true,
      minimum: 4,
    });
    expect(queryClient.getQueryState(["dashboard", "2026-04-12"])?.isInvalidated).toBe(true);
  });

  it("soft-archives an active Domain, reuses its name, reactivates an Archived Domain, and surfaces 409 duplicate name on reactivation collision", async () => {
    const user = userEvent.setup();
    let domains: DomainResponse[] = [
      makeDomain({ domain_id: 1, domain_name: "Coding", is_primary: true, minimum: 2, is_active: true }),
      makeDomain({ domain_id: 2, domain_name: "Old Reading", is_primary: false, minimum: 1, is_active: false }),
    ];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.includes("/domains?include_archived=true") && method === "GET") {
          return jsonResponse(domains);
        }
        if (url.includes("/domains") && method === "GET") {
          return jsonResponse(domains.filter((d) => d.is_active));
        }
        if (url.endsWith("/domains/1") && method === "DELETE") {
          domains = domains.map((d) => (d.domain_id === 1 ? { ...d, is_active: false } : d));
          return jsonResponse(domains.find((d) => d.domain_id === 1));
        }
        if (url.endsWith("/domains") && method === "POST") {
          const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
          const created = makeDomain({
            domain_id: 3,
            domain_name: String(body.domain_name),
            description: (body.description as string | null) ?? null,
            is_primary: Boolean(body.is_primary),
            minimum: Number(body.minimum),
            is_active: true,
          });
          domains = [...domains, created];
          return jsonResponse(created, 201);
        }
        if (url.endsWith("/domains/1/reactivate") && method === "POST") {
          return jsonResponse(
            {
              code: "DOMAIN_NAME_ALREADY_EXISTS",
              detail: "An active domain named 'Coding' already exists.",
            },
            409
          );
        }
        if (url.endsWith("/domains/2/reactivate") && method === "POST") {
          domains = domains.map((d) => (d.domain_id === 2 ? { ...d, is_active: true } : d));
          return jsonResponse(domains.find((d) => d.domain_id === 2));
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainsApp();

    // Archive active "Coding"
    const codingCard = (await screen.findByText("Coding")).closest("article");
    await user.click(within(codingCard!).getByRole("button", { name: /^archive$/i }));
    await screen.findByText(/no domains found/i);

    // Reuse "Coding" name for a new active Domain
    await user.click(screen.getByRole("button", { name: /new domain/i }));
    const createDialog = await screen.findByRole("dialog", { name: /new domain/i });
    await user.type(within(createDialog).getByLabelText(/domain name/i), "Coding");
    await user.click(within(createDialog).getByRole("button", { name: /create domain/i }));
    expect(await screen.findByText("Coding")).toBeInTheDocument();

    // Toggle Include archived to view archived "Coding" (id 1) and "Old Reading" (id 2)
    await user.click(screen.getByLabelText(/include archived/i));
    const archivedSection = await screen.findByRole("region", { name: /archived domains/i });

    // Reactivating archived "Coding" collides with the new active "Coding" -> 409 banner
    const archivedCodingCard = within(archivedSection).getByText("Coding").closest("article");
    await user.click(within(archivedCodingCard!).getByRole("button", { name: /reactivate/i }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/already exists/i);

    // Reactivating non-colliding "Old Reading" succeeds
    const oldReadingCard = within(archivedSection).getByText("Old Reading").closest("article");
    await user.click(within(oldReadingCard!).getByRole("button", { name: /reactivate/i }));

    const secondarySection = await screen.findByRole("region", { name: /secondary domains/i });
    expect(within(secondarySection).getByText("Old Reading")).toBeInTheDocument();
  });

  it("surfaces 409 DOMAIN_NAME_ALREADY_EXISTS, 409 DOMAIN_ARCHIVED, and 422 validation error banners on Domain mutations", async () => {
    const user = userEvent.setup();
    const domains: DomainResponse[] = [
      makeDomain({ domain_id: 1, domain_name: "Coding", is_primary: true, minimum: 2, is_active: true }),
    ];
    let createAttempt = 0;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.includes("/domains") && method === "GET") {
          return jsonResponse(domains);
        }
        if (url.endsWith("/domains") && method === "POST") {
          createAttempt += 1;
          if (createAttempt === 1) {
            return jsonResponse(
              { code: "DOMAIN_NAME_ALREADY_EXISTS", detail: "Domain 'Coding' already exists." },
              409
            );
          }
          return jsonResponse(
            {
              code: "VALIDATION_ERROR",
              detail: [{ msg: "String should have at most 100 characters" }],
            },
            422
          );
        }
        if (url.endsWith("/domains/1") && method === "PATCH") {
          return jsonResponse(
            { code: "DOMAIN_ARCHIVED", detail: "Archived domains cannot be modified." },
            409
          );
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainsApp();
    await screen.findByText("Coding");

    // 409 DOMAIN_NAME_ALREADY_EXISTS on create
    await user.click(screen.getByRole("button", { name: /new domain/i }));
    const createDialog = await screen.findByRole("dialog", { name: /new domain/i });
    await user.type(within(createDialog).getByLabelText(/domain name/i), "Coding");
    await user.click(within(createDialog).getByRole("button", { name: /create domain/i }));
    expect(await within(createDialog).findByRole("alert")).toHaveTextContent(
      /domain 'coding' already exists/i
    );

    // 422 validation error on create
    await user.click(within(createDialog).getByRole("button", { name: /create domain/i }));
    expect(await within(createDialog).findByRole("alert")).toHaveTextContent(
      /at most 100 characters/i
    );

    // Close create modal and trigger 409 DOMAIN_ARCHIVED on edit
    await user.click(within(createDialog).getByRole("button", { name: /cancel/i }));
    const codingCard = screen.getByText("Coding").closest("article");
    await user.click(within(codingCard!).getByRole("button", { name: /edit/i }));
    const editDialog = await screen.findByRole("dialog", { name: /edit domain/i });
    await user.click(within(editDialog).getByRole("button", { name: /save changes/i }));
    expect(await within(editDialog).findByRole("alert")).toHaveTextContent(
      /archived domains cannot be modified/i
    );
  });

  it("expands a Domain to view Tasks with Include inactive toggle, MVD/Inactive badges, and full Task CRUD + soft-deactivation", async () => {
    const user = userEvent.setup();
    const domains: DomainResponse[] = [
      makeDomain({ domain_id: 1, domain_name: "Coding", is_primary: true, minimum: 2, is_active: true }),
    ];
    let tasks: TaskResponse[] = [
      makeTask({ task_id: 10, domain_id: 1, description: "Solve 1 LeetCode", is_mvd: true, is_active: true }),
      makeTask({ task_id: 11, domain_id: 1, description: "Write unit tests", is_mvd: false, is_active: true }),
      makeTask({ task_id: 12, domain_id: 1, description: "Old archived task", is_mvd: false, is_active: false }),
    ];

    const requestedUrls: string[] = [];
    let createdTaskPayload: Record<string, unknown> | null = null;
    let patchedTaskPayload: Record<string, unknown> | null = null;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        requestedUrls.push(`${method} ${url}`);
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.includes("/domains/1/tasks?include_archived=true") && method === "GET") {
          return jsonResponse(tasks);
        }
        if (url.endsWith("/domains/1/tasks") && method === "GET") {
          return jsonResponse(tasks.filter((t) => t.is_active));
        }
        if (url.endsWith("/domains/1/tasks") && method === "POST") {
          const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
          createdTaskPayload = body;
          const created = makeTask({
            task_id: 13,
            domain_id: 1,
            description: String(body.description),
            is_mvd: Boolean(body.is_mvd),
            is_active: true,
          });
          tasks = [...tasks, created];
          return jsonResponse(created, 201);
        }
        const patchTaskMatch = url.match(/\/tasks\/(\d+)$/);
        if (patchTaskMatch && method === "PATCH") {
          const taskId = Number(patchTaskMatch[1]);
          const existing = tasks.find((t) => t.task_id === taskId);
          if (!existing) {
            return jsonResponse({ code: "NOT_FOUND", detail: "Task not found" }, 404);
          }
          const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
          patchedTaskPayload = body;
          const updated = makeTask({
            ...existing,
            description: (body.description as string) ?? existing.description,
            is_mvd: "is_mvd" in body ? Boolean(body.is_mvd) : existing.is_mvd,
            is_active: "is_active" in body ? Boolean(body.is_active) : existing.is_active,
          });
          tasks = tasks.map((t) => (t.task_id === taskId ? updated : t));
          return jsonResponse(updated);
        }
        if (url.endsWith("/tasks/10") && method === "DELETE") {
          tasks = tasks.map((t) => (t.task_id === 10 ? { ...t, is_active: false } : t));
          return jsonResponse(tasks.find((t) => t.task_id === 10));
        }
        if (url.includes("/domains") && method === "GET") {
          return jsonResponse(domains);
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainsApp();

    const codingCard = (await screen.findByText("Coding")).closest("article");
    await user.click(within(codingCard!).getByRole("button", { name: /tasks/i }));

    // Active tasks visible, MVD badged, inactive hidden initially
    const leetcodeRow = (await within(codingCard!).findByText("Solve 1 LeetCode")).closest("li");
    expect(leetcodeRow).not.toBeNull();
    expect(within(leetcodeRow!).getByText("MVD")).toBeInTheDocument();
    expect(within(codingCard!).getByText("Write unit tests")).toBeInTheDocument();
    expect(within(codingCard!).queryByText("Old archived task")).not.toBeInTheDocument();

    // Toggle Include inactive -> calls GET /domains/1/tasks?include_archived=true
    await user.click(within(codingCard!).getByLabelText(/include inactive/i));
    const inactiveRow = (await within(codingCard!).findByText("Old archived task")).closest("li");
    expect(inactiveRow).not.toBeNull();
    expect(within(inactiveRow!).getByText("Inactive")).toBeInTheDocument();
    expect(requestedUrls.some((entry) => entry.includes("GET /api/domains/1/tasks?include_archived=true"))).toBe(true);

    // Create a new Task
    await user.click(within(codingCard!).getByRole("button", { name: /add task/i }));
    const createTaskDialog = await screen.findByRole("dialog", { name: /new task/i });
    await user.type(within(createTaskDialog).getByLabelText(/task description/i), "Review PRs");
    await user.click(within(createTaskDialog).getByLabelText(/mvd task/i));
    await user.click(within(createTaskDialog).getByRole("button", { name: /create task/i }));

    expect(await within(codingCard!).findByText("Review PRs")).toBeInTheDocument();
    expect(createdTaskPayload).toEqual({
      description: "Review PRs",
      is_mvd: true,
      is_recurring: true,
    });

    // Edit an existing Task (description, is_mvd)
    const unitTestsRow = within(codingCard!).getByText("Write unit tests").closest("li");
    await user.click(within(unitTestsRow!).getByRole("button", { name: /edit/i }));
    const editTaskDialog = await screen.findByRole("dialog", { name: /edit task/i });
    const descInput = within(editTaskDialog).getByLabelText(/task description/i);
    await user.clear(descInput);
    await user.type(descInput, "Write integration tests");
    await user.click(within(editTaskDialog).getByLabelText(/mvd task/i));
    await user.click(within(editTaskDialog).getByRole("button", { name: /save changes/i }));

    expect(await within(codingCard!).findByText("Write integration tests")).toBeInTheDocument();
    expect(patchedTaskPayload).toEqual({
      description: "Write integration tests",
      is_mvd: true,
      is_recurring: true,
      is_active: true,
    });

    // Reactivate an inactive Task by toggling is_active in the edit modal
    const archivedTaskRow = within(codingCard!).getByText("Old archived task").closest("li");
    await user.click(within(archivedTaskRow!).getByRole("button", { name: /edit/i }));
    const reactivateTaskDialog = await screen.findByRole("dialog", { name: /edit task/i });
    const activeCheckbox = within(reactivateTaskDialog).getByLabelText(/active task/i);
    expect(activeCheckbox).not.toBeChecked();
    await user.click(activeCheckbox);
    await user.click(within(reactivateTaskDialog).getByRole("button", { name: /save changes/i }));

    expect(patchedTaskPayload).toEqual({
      description: "Old archived task",
      is_mvd: false,
      is_recurring: true,
      is_active: true,
    });
    const reactivatedTaskRow = (await within(codingCard!).findByText("Old archived task")).closest("li");
    expect(within(reactivatedTaskRow!).queryByText("Inactive")).not.toBeInTheDocument();

    // Soft-deactivate an active Task (DELETE /tasks/10)
    const liveLeetcodeRow = within(codingCard!).getByText("Solve 1 LeetCode").closest("li");
    await user.click(within(liveLeetcodeRow!).getByRole("button", { name: /deactivate/i }));

    const deactivatedRow = (await within(codingCard!).findByText("Solve 1 LeetCode")).closest("li");
    expect(within(deactivatedRow!).getByText("Inactive")).toBeInTheDocument();
  });

  it("disables write controls with a clear Read-only badge on Archived Domains and surfaces 409/422 task errors", async () => {
    const user = userEvent.setup();
    const activeDomain = makeDomain({
      domain_id: 1,
      domain_name: "Coding",
      is_primary: true,
      minimum: 1,
      is_active: true,
    });
    const archivedDomain = makeDomain({
      domain_id: 2,
      domain_name: "Old Fitness",
      is_primary: false,
      minimum: 1,
      is_active: false,
    });
    const archivedTasks: TaskResponse[] = [
      makeTask({ task_id: 20, domain_id: 2, description: "Run 5k", is_mvd: true, is_active: true }),
    ];

    let createTaskAttempt = 0;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.includes("/domains?include_archived=true") && method === "GET") {
          return jsonResponse([activeDomain, archivedDomain]);
        }
        if (url.endsWith("/domains/2/tasks") && method === "GET") {
          return jsonResponse(archivedTasks);
        }
        if (url.endsWith("/domains/1/tasks") && method === "GET") {
          return jsonResponse([]);
        }
        if (url.endsWith("/domains/1/tasks") && method === "POST") {
          createTaskAttempt += 1;
          if (createTaskAttempt === 1) {
            return jsonResponse(
              { code: "DOMAIN_ARCHIVED", detail: "Cannot add tasks to an archived domain." },
              409
            );
          }
          return jsonResponse(
            {
              code: "VALIDATION_ERROR",
              detail: [{ msg: "String should have at most 200 characters" }],
            },
            422
          );
        }
        if (url.includes("/domains") && method === "GET") {
          return jsonResponse([activeDomain]);
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainsApp();
    await screen.findByText("Coding");

    // Show archived domains and inspect read-only controls on Archived Domain + its Tasks
    await user.click(screen.getByLabelText(/include archived/i));
    const archivedCard = (await screen.findByText("Old Fitness")).closest("article");
    expect(within(archivedCard!).getByText("Archived")).toBeInTheDocument();
    expect(within(archivedCard!).getByText(/Read-only/i)).toBeInTheDocument();
    expect(within(archivedCard!).getByRole("button", { name: /^edit$/i })).toBeDisabled();

    await user.click(within(archivedCard!).getByRole("button", { name: /tasks/i }));
    const runRow = (await within(archivedCard!).findByText("Run 5k")).closest("li");
    expect(runRow).not.toBeNull();
    expect(within(archivedCard!).getByRole("button", { name: /add task/i })).toBeDisabled();
    expect(within(runRow!).getByRole("button", { name: /edit/i })).toBeDisabled();
    expect(within(runRow!).getByRole("button", { name: /deactivate/i })).toBeDisabled();

    // Verify 409 DOMAIN_ARCHIVED and 422 validation error banners when task creation fails on backend
    const codingCard = screen.getByText("Coding").closest("article");
    await user.click(within(codingCard!).getByRole("button", { name: /tasks/i }));
    await user.click(await within(codingCard!).findByRole("button", { name: /add task/i }));
    const createTaskDialog = await screen.findByRole("dialog", { name: /new task/i });
    await user.type(within(createTaskDialog).getByLabelText(/task description/i), "Stale task");
    await user.click(within(createTaskDialog).getByRole("button", { name: /create task/i }));
    expect(await within(createTaskDialog).findByRole("alert")).toHaveTextContent(
      /cannot add tasks to an archived domain/i
    );

    await user.click(within(createTaskDialog).getByRole("button", { name: /create task/i }));
    expect(await within(createTaskDialog).findByRole("alert")).toHaveTextContent(
      /at most 200 characters/i
    );
  });

  it("displays X / 3 Primary count, disables Primary checkbox at 3 active Primary Domains for create/secondary edit, allows editing existing Primary, and surfaces 409 PRIMARY_DOMAIN_LIMIT_REACHED on reactivate", async () => {
    const user = userEvent.setup();
    const domains: DomainResponse[] = [
      makeDomain({ domain_id: 1, domain_name: "Coding", is_primary: true, is_active: true }),
      makeDomain({ domain_id: 2, domain_name: "Fitness", is_primary: true, is_active: true }),
      makeDomain({ domain_id: 3, domain_name: "Writing", is_primary: true, is_active: true }),
      makeDomain({ domain_id: 4, domain_name: "Reading", is_primary: false, is_active: true }),
      makeDomain({ domain_id: 5, domain_name: "Old Primary", is_primary: true, is_active: false }),
    ];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.includes("/domains?include_archived=true") && method === "GET") {
          return jsonResponse(domains);
        }
        if (url.includes("/domains") && method === "GET") {
          return jsonResponse(domains.filter((d) => d.is_active));
        }
        if (url.endsWith("/domains/5/reactivate") && method === "POST") {
          return jsonResponse(
            {
              code: "PRIMARY_DOMAIN_LIMIT_REACHED",
              detail: "You can have at most 3 active Primary Domains.",
            },
            409
          );
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainsApp();

    expect(await screen.findByText("3 / 3 Primary")).toBeInTheDocument();

    // Creating a new Domain at 3/3 Primary disables Primary checkbox and shows hint
    await user.click(screen.getByRole("button", { name: /new domain/i }));
    const createDialog = await screen.findByRole("dialog", { name: /new domain/i });
    expect(within(createDialog).getByLabelText(/primary domain/i)).toBeDisabled();
    expect(
      within(createDialog).getByText(
        /maximum of 3 active primary domains reached — archive or demote one first\./i
      )
    ).toBeInTheDocument();
    await user.click(within(createDialog).getByRole("button", { name: /cancel/i }));

    // Editing a Secondary Domain at 3/3 Primary also disables Primary checkbox
    const readingCard = screen.getByText("Reading").closest("article")!;
    await user.click(within(readingCard).getByRole("button", { name: /edit/i }));
    const editSecondaryDialog = await screen.findByRole("dialog", { name: /edit domain/i });
    expect(within(editSecondaryDialog).getByLabelText(/primary domain/i)).toBeDisabled();
    await user.click(within(editSecondaryDialog).getByRole("button", { name: /cancel/i }));

    // Editing an existing Primary Domain keeps checkbox enabled so user can demote it
    const codingCard = screen.getByText("Coding").closest("article")!;
    await user.click(within(codingCard).getByRole("button", { name: /edit/i }));
    const editPrimaryDialog = await screen.findByRole("dialog", { name: /edit domain/i });
    const primaryCheckbox = within(editPrimaryDialog).getByLabelText(/primary domain/i);
    expect(primaryCheckbox).toBeEnabled();
    expect(primaryCheckbox).toBeChecked();
    await user.click(within(editPrimaryDialog).getByRole("button", { name: /cancel/i }));

    // Reactivating an archived Primary Domain surfaces 409 PRIMARY_DOMAIN_LIMIT_REACHED banner
    await user.click(screen.getByLabelText(/include archived/i));
    const archivedSection = await screen.findByRole("region", { name: /archived domains/i });
    const oldPrimaryCard = within(archivedSection).getByText("Old Primary").closest("article")!;
    await user.click(within(oldPrimaryCard).getByRole("button", { name: /reactivate/i }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/primary domain limit reached/i);
    expect(alert).toHaveTextContent(/at most 3 active primary domains/i);
  });

  it("hides Deactivate button and Active Task checkbox for one-off tasks", async () => {
    const user = userEvent.setup();
    const codingDomain = makeDomain({
      domain_id: 1,
      domain_name: "Coding",
      is_primary: true,
      minimum: 1,
      is_active: true,
    });
    const tasks: TaskResponse[] = [
      makeTask({
        task_id: 10,
        domain_id: 1,
        description: "Daily LeetCode",
        is_mvd: true,
        is_active: true,
        is_recurring: true,
      }),
      makeTask({
        task_id: 11,
        domain_id: 1,
        description: "Submit expense report",
        is_mvd: false,
        is_active: true,
        is_recurring: false,
      }),
    ];

    let patchedTaskPayload: Record<string, unknown> | null = null;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.includes("/domains/1/tasks") && method === "GET") {
          return jsonResponse(tasks);
        }
        if (url.endsWith("/tasks/11") && method === "PATCH") {
          patchedTaskPayload = JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>;
          return jsonResponse({ ...tasks[1], ...patchedTaskPayload });
        }
        if (url.includes("/domains") && method === "GET") {
          return jsonResponse([codingDomain]);
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainsApp();
    await screen.findByText("Coding");

    const codingCard = screen.getByText("Coding").closest("article")!;
    await user.click(within(codingCard).getByRole("button", { name: /tasks/i }));

    const recurringRow = (await within(codingCard).findByText("Daily LeetCode")).closest("li")!;
    expect(within(recurringRow).getByRole("button", { name: /deactivate/i })).toBeInTheDocument();

    const oneOffRow = (await within(codingCard).findByText("Submit expense report")).closest("li")!;
    expect(within(oneOffRow).getByText("One-off")).toBeInTheDocument();
    expect(within(oneOffRow).queryByRole("button", { name: /deactivate/i })).not.toBeInTheDocument();

    // Edit modal hides Active Task checkbox for one-off tasks and omits is_active on PATCH
    await user.click(within(oneOffRow).getByRole("button", { name: /edit/i }));
    const editDialog = await screen.findByRole("dialog", { name: /edit task/i });
    expect(within(editDialog).queryByLabelText(/active task/i)).not.toBeInTheDocument();
    await user.click(within(editDialog).getByRole("button", { name: /save changes/i }));

    expect(patchedTaskPayload).toEqual({
      description: "Submit expense report",
      is_mvd: false,
      is_recurring: false,
    });
  });

  it("reveals past one-off tasks with a Past badge when Include inactive & past is toggled", async () => {
    const user = userEvent.setup();
    const codingDomain = makeDomain({
      domain_id: 1,
      domain_name: "Coding",
      is_primary: true,
      minimum: 1,
      is_active: true,
    });
    const activeTasks: TaskResponse[] = [
      makeTask({
        task_id: 10,
        domain_id: 1,
        description: "Daily LeetCode",
        is_mvd: true,
        is_active: true,
        is_recurring: true,
        active_from: "2026-01-01",
      }),
    ];
    const allTasks: TaskResponse[] = [
      ...activeTasks,
      makeTask({
        task_id: 12,
        domain_id: 1,
        description: "Ship hotfix PR",
        is_mvd: false,
        is_active: true,
        is_recurring: false,
        active_from: "2026-01-01",
      }),
    ];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/auth/me")) {
          return jsonResponse({ user_id: 1, email: "varun@example.com", display_name: "Varun" });
        }
        if (url.includes("/domains/1/tasks?include_archived=true") && method === "GET") {
          return jsonResponse(allTasks);
        }
        if (url.endsWith("/domains/1/tasks") && method === "GET") {
          return jsonResponse(activeTasks);
        }
        if (url.includes("/domains") && method === "GET") {
          return jsonResponse([codingDomain]);
        }
        return jsonResponse({ code: "NOT_FOUND", detail: "Not found" }, 404);
      })
    );

    renderDomainsApp();
    await screen.findByText("Coding");

    const codingCard = screen.getByText("Coding").closest("article")!;
    await user.click(within(codingCard).getByRole("button", { name: /tasks/i }));

    expect(await within(codingCard).findByText("Daily LeetCode")).toBeInTheDocument();
    expect(within(codingCard).queryByText("Ship hotfix PR")).not.toBeInTheDocument();

    await user.click(within(codingCard).getByLabelText(/include inactive & past/i));

    const pastOneOffRow = (await within(codingCard).findByText("Ship hotfix PR")).closest("li")!;
    expect(within(pastOneOffRow).getByText("One-off")).toBeInTheDocument();
    expect(within(pastOneOffRow).getByText("Past (2026-01-01)")).toBeInTheDocument();
    expect(within(pastOneOffRow).queryByRole("button", { name: /deactivate/i })).not.toBeInTheDocument();
  });
});

export { makeDomain, makeTask };
