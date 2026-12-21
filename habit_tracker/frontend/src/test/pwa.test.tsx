import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { InstallAppButton } from "../components/InstallAppButton";

const originalUserAgent = navigator.userAgent;

afterEach(() => {
  Object.defineProperty(navigator, "userAgent", {
    value: originalUserAgent,
    configurable: true,
  });
});

describe("InstallAppButton", () => {
  it("stays hidden when no install prompt is available on desktop", () => {
    render(<InstallAppButton />);
    expect(screen.queryByRole("button", { name: /install app/i })).not.toBeInTheDocument();
  });

  it("shows install button on beforeinstallprompt and triggers native prompt", async () => {
    const user = userEvent.setup();
    render(<InstallAppButton />);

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

    const button = screen.getByRole("button", { name: /install app/i });
    await user.click(button);

    expect(promptMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("button", { name: /install app/i })).not.toBeInTheDocument();
  });

  it("shows iOS Add to Home Screen instructions on iPhone Safari", async () => {
    const user = userEvent.setup();
    Object.defineProperty(navigator, "userAgent", {
      value: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15",
      configurable: true,
    });

    render(<InstallAppButton />);

    const button = screen.getByRole("button", { name: /install app/i });
    await user.click(button);

    expect(screen.getByText(/Add to Home Screen/i)).toBeInTheDocument();
  });
});
