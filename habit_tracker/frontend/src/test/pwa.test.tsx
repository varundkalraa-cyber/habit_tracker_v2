import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  INSTALL_BANNER_DISMISSED_KEY,
  InstallAppBanner,
  InstallAppButton,
  resetPwaInstallStoreForTests,
} from "../components/InstallAppButton";

const originalUserAgent = navigator.userAgent;
const originalMatchMedia = window.matchMedia;

beforeEach(() => {
  window.localStorage.clear();
  Object.defineProperty(navigator, "userAgent", {
    value: originalUserAgent,
    configurable: true,
  });
  window.matchMedia = originalMatchMedia;
  resetPwaInstallStoreForTests();
});

afterEach(() => {
  Object.defineProperty(navigator, "userAgent", {
    value: originalUserAgent,
    configurable: true,
  });
  window.matchMedia = originalMatchMedia;
});

describe("InstallAppBanner & InstallAppButton", () => {
  it("renders a prominent Install App banner by default and triggers native beforeinstallprompt", async () => {
    const user = userEvent.setup();
    render(
      <>
        <InstallAppButton />
        <InstallAppBanner />
      </>
    );

    expect(screen.getByText("Install HabitTracker App")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^install app$/i })).not.toBeInTheDocument();

    const promptMock = vi.fn().mockResolvedValue(undefined);
    const promptEvent = new Event("beforeinstallprompt") as Event & {
      prompt: () => Promise<void>;
      userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
    };
    promptEvent.prompt = promptMock;
    promptEvent.userChoice = Promise.resolve({ outcome: "accepted", platform: "web" });

    act(() => {
      window.dispatchEvent(promptEvent);
    });

    await user.click(screen.getByRole("button", { name: /install habittracker app/i }));

    expect(promptMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("Install HabitTracker App")).not.toBeInTheDocument();
  });

  it("collapses banner into a visible header Install pill when dismissed", async () => {
    const user = userEvent.setup();
    render(
      <>
        <InstallAppButton />
        <InstallAppBanner />
      </>
    );

    await user.click(screen.getByRole("button", { name: /dismiss install banner/i }));

    expect(window.localStorage.getItem(INSTALL_BANNER_DISMISSED_KEY)).toBe("true");
    expect(screen.queryByText("Install HabitTracker App")).not.toBeInTheDocument();

    const pillButton = screen.getByRole("button", { name: /^install app$/i });
    expect(pillButton).toBeInTheDocument();
    expect(pillButton).toHaveTextContent("Install");
  });

  it("shows iOS Add to Home Screen instructions when clicked on iPhone Safari", async () => {
    const user = userEvent.setup();
    Object.defineProperty(navigator, "userAgent", {
      value: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15",
      configurable: true,
    });
    resetPwaInstallStoreForTests();

    render(<InstallAppBanner />);

    await user.click(screen.getByRole("button", { name: /install habittracker app/i }));
    expect(screen.getByText(/Add to Home Screen/i)).toBeInTheDocument();
  });

  it("hides both banner and pill when already installed in standalone mode", () => {
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query === "(display-mode: standalone)",
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
    resetPwaInstallStoreForTests();

    render(
      <>
        <InstallAppButton />
        <InstallAppBanner />
      </>
    );

    expect(screen.queryByText("Install HabitTracker App")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^install app$/i })).not.toBeInTheDocument();
  });
});
