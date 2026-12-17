import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes, createQueryClient } from "../../App";
import { ThemeProvider } from "../../context/ThemeContext";
import { Badge, Banner, Modal, StatusBadge } from "../ui";

function renderApp(initialEntries: string[] = ["/"]) {
  const queryClient = createQueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <MemoryRouter initialEntries={initialEntries}>
          <AppRoutes />
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("ThemeProvider, Navigation Shell & UI Primitives", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
  });

  it("defaults to dark theme, toggles to light, and persists to localStorage", async () => {
    const user = userEvent.setup();
    renderApp(["/"]);

    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("habit_tracker_theme")).toBe("dark");

    await user.click(screen.getByRole("button", { name: /switch to light mode/i }));

    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem("habit_tracker_theme")).toBe("light");
  });

  it("restores persisted light theme on load", () => {
    window.localStorage.setItem("habit_tracker_theme", "light");
    renderApp(["/"]);

    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(screen.getByRole("button", { name: /switch to dark mode/i })).toBeInTheDocument();
  });

  it("renders desktop and mobile navigation and routes across placeholder screens", async () => {
    const user = userEvent.setup();
    renderApp(["/"]);

    expect(screen.getByRole("navigation", { name: /primary navigation/i })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: /mobile navigation/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Today" })).toBeInTheDocument();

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
