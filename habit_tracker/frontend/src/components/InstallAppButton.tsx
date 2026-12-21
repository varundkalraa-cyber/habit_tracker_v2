import { Download, Share, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "./ui";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
}

function isStandaloneMode(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  const nav = window.navigator as Navigator & { standalone?: boolean };
  return (
    nav.standalone === true ||
    (typeof window.matchMedia === "function" &&
      window.matchMedia("(display-mode: standalone)").matches)
  );
}

function isIosDevice(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  return /iPhone|iPad|iPod/i.test(window.navigator.userAgent);
}

export function InstallAppButton() {
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [isInstalled, setIsInstalled] = useState<boolean>(() => isStandaloneMode());
  const [showIosHint, setShowIosHint] = useState(false);
  const isIos = isIosDevice();

  useEffect(() => {
    if (isInstalled) {
      return;
    }

    const handleBeforeInstallPrompt = (event: Event) => {
      event.preventDefault();
      setDeferredPrompt(event as BeforeInstallPromptEvent);
    };

    const handleAppInstalled = () => {
      setIsInstalled(true);
      setDeferredPrompt(null);
      setShowIosHint(false);
    };

    window.addEventListener("beforeinstallprompt", handleBeforeInstallPrompt);
    window.addEventListener("appinstalled", handleAppInstalled);

    return () => {
      window.removeEventListener("beforeinstallprompt", handleBeforeInstallPrompt);
      window.removeEventListener("appinstalled", handleAppInstalled);
    };
  }, [isInstalled]);

  if (isInstalled || (!deferredPrompt && !isIos)) {
    return null;
  }

  const handleClick = async () => {
    if (deferredPrompt) {
      await deferredPrompt.prompt();
      const { outcome } = await deferredPrompt.userChoice;
      if (outcome === "accepted") {
        setIsInstalled(true);
      }
      setDeferredPrompt(null);
      return;
    }

    if (isIos) {
      setShowIosHint((prev) => !prev);
    }
  };

  return (
    <div className="relative">
      <Button
        variant="ghost"
        size="sm"
        onClick={handleClick}
        aria-label="Install app"
      >
        <Download className="h-4 w-4 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
        <span className="hidden sm:inline">Install</span>
      </Button>

      {showIosHint ? (
        <div
          role="dialog"
          aria-label="Install on iPhone or iPad"
          className="absolute right-0 mt-2 w-64 rounded-xl border border-slate-200 bg-white p-3 text-xs text-slate-700 shadow-lg dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
        >
          <div className="mb-1 flex items-center justify-between font-semibold text-slate-900 dark:text-white">
            <span>Install HabitTracker</span>
            <button
              type="button"
              onClick={() => setShowIosHint(false)}
              aria-label="Close install instructions"
              className="rounded p-0.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
          <p className="leading-relaxed">
            Tap <Share className="mx-0.5 inline h-3.5 w-3.5 align-text-bottom" aria-hidden="true" />{" "}
            <strong>Share</strong> in Safari, then choose <strong>Add to Home Screen</strong>.
          </p>
        </div>
      ) : null}
    </div>
  );
}
