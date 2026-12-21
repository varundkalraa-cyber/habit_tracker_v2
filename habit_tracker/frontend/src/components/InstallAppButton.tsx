import { Download, MoreVertical, Share, X } from "lucide-react";
import { useEffect, useSyncExternalStore, useState } from "react";
import { Button } from "./ui";

export const INSTALL_BANNER_DISMISSED_KEY = "habit_tracker_install_banner_dismissed";

export interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
}

interface PwaStoreState {
  deferredPrompt: BeforeInstallPromptEvent | null;
  isInstalled: boolean;
  isBannerDismissed: boolean;
}

const INSTALLED_DISPLAY_MODES = [
  "(display-mode: standalone)",
  "(display-mode: minimal-ui)",
  "(display-mode: fullscreen)",
  "(display-mode: window-controls-overlay)",
] as const;

function detectStandalone(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  const nav = window.navigator as Navigator & { standalone?: boolean };
  if (nav.standalone === true) {
    return true;
  }
  if (typeof window.matchMedia !== "function") {
    return false;
  }
  return INSTALLED_DISPLAY_MODES.some((query) => window.matchMedia(query).matches);
}

function readDismissedFromStorage(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  try {
    return window.localStorage.getItem(INSTALL_BANNER_DISMISSED_KEY) === "true";
  } catch {
    return false;
  }
}

let state: PwaStoreState = {
  deferredPrompt: null,
  isInstalled: detectStandalone(),
  isBannerDismissed: readDismissedFromStorage(),
};

const listeners = new Set<() => void>();

function emitChange() {
  for (const listener of listeners) {
    listener();
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function getSnapshot(): PwaStoreState {
  return state;
}

if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (event: Event) => {
    event.preventDefault();
    state = {
      ...state,
      deferredPrompt: event as BeforeInstallPromptEvent,
    };
    emitChange();
  });

  window.addEventListener("appinstalled", () => {
    state = {
      ...state,
      isInstalled: true,
      deferredPrompt: null,
    };
    emitChange();
  });
}

export function resetPwaInstallStoreForTests() {
  state = {
    deferredPrompt: null,
    isInstalled: detectStandalone(),
    isBannerDismissed: readDismissedFromStorage(),
  };
  emitChange();
}

function setBannerDismissed(dismissed: boolean) {
  try {
    if (dismissed) {
      window.localStorage.setItem(INSTALL_BANNER_DISMISSED_KEY, "true");
    } else {
      window.localStorage.removeItem(INSTALL_BANNER_DISMISSED_KEY);
    }
  } catch {
    // Ignore storage errors
  }
  state = {
    ...state,
    isBannerDismissed: dismissed,
  };
  emitChange();
}

async function triggerNativeInstall(): Promise<boolean> {
  const promptEvent = state.deferredPrompt;
  if (!promptEvent) {
    return false;
  }
  await promptEvent.prompt();
  const { outcome } = await promptEvent.userChoice;
  state = {
    ...state,
    deferredPrompt: null,
    isInstalled: outcome === "accepted" ? true : state.isInstalled,
  };
  emitChange();
  return true;
}

function getPlatformType(): "ios" | "android" | "desktop" {
  if (typeof window === "undefined") {
    return "desktop";
  }
  const ua = window.navigator.userAgent;
  if (/iPhone|iPad|iPod/i.test(ua)) {
    return "ios";
  }
  if (/Android/i.test(ua)) {
    return "android";
  }
  return "desktop";
}

function ManualInstallHint({ onClose }: { onClose: () => void }) {
  const platform = getPlatformType();

  return (
    <div className="mt-3 flex items-start justify-between gap-2 rounded-lg border border-emerald-500/30 bg-white/80 px-3 py-2 text-xs text-slate-700 dark:bg-slate-900/90 dark:text-slate-200">
      <div className="leading-relaxed">
        {platform === "ios" ? (
          <span>
            In Safari, tap <Share className="mx-0.5 inline h-3.5 w-3.5 align-text-bottom" aria-hidden="true" />{" "}
            <strong>Share</strong> at the bottom, then tap <strong>Add to Home Screen</strong>.
          </span>
        ) : platform === "android" ? (
          <span>
            Tap your browser&apos;s{" "}
            <MoreVertical className="mx-0.5 inline h-3.5 w-3.5 align-text-bottom" aria-hidden="true" />{" "}
            <strong>menu</strong> (top-right), then tap <strong>Install app</strong> or{" "}
            <strong>Add to Home screen</strong>.
          </span>
        ) : (
          <span>
            Click the <strong>Install</strong> icon in your browser&apos;s address bar (or browser menu →{" "}
            <strong>Install HabitTracker</strong>).
          </span>
        )}
      </div>
      <button
        type="button"
        onClick={onClose}
        aria-label="Close install instructions"
        className="shrink-0 rounded p-0.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
      >
        <X className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
    </div>
  );
}

export function InstallAppBanner({ className = "" }: { className?: string }) {
  const { isInstalled, isBannerDismissed } = useSyncExternalStore(subscribe, getSnapshot);
  const [showManualHint, setShowManualHint] = useState(false);

  useEffect(() => {
    const syncStandalone = () => {
      const currentStandalone = detectStandalone();
      if (currentStandalone !== state.isInstalled) {
        state = { ...state, isInstalled: currentStandalone };
        emitChange();
      }
    };

    syncStandalone();

    if (typeof window.matchMedia !== "function") {
      return;
    }

    const mediaQueries = INSTALLED_DISPLAY_MODES.map((query) => window.matchMedia(query));
    for (const mq of mediaQueries) {
      mq.addEventListener?.("change", syncStandalone);
    }
    return () => {
      for (const mq of mediaQueries) {
        mq.removeEventListener?.("change", syncStandalone);
      }
    };
  }, []);

  if (isInstalled || isBannerDismissed) {
    return null;
  }

  const handleInstallClick = async () => {
    const usedNativePrompt = await triggerNativeInstall();
    if (!usedNativePrompt) {
      setShowManualHint((prev) => !prev);
    }
  };

  return (
    <section
      aria-label="Install HabitTracker app"
      className={`rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3.5 shadow-xs dark:border-emerald-500/30 dark:bg-emerald-500/10 ${className}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <img
            src="/icons/icon-192.png"
            alt=""
            className="h-9 w-9 shrink-0 rounded-lg object-cover ring-1 ring-emerald-500/30"
          />
          <div>
            <p className="text-sm font-semibold text-slate-900 dark:text-white">
              Install HabitTracker App
            </p>
            <p className="text-xs text-slate-600 dark:text-slate-300">
              Add to your phone or desktop for instant fullscreen access.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="primary"
            size="sm"
            onClick={handleInstallClick}
            aria-label="Install HabitTracker app"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Install App</span>
          </Button>
          <button
            type="button"
            onClick={() => setBannerDismissed(true)}
            aria-label="Dismiss install banner"
            className="rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-emerald-500/15 hover:text-slate-800 dark:text-slate-400 dark:hover:text-white"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      {showManualHint ? <ManualInstallHint onClose={() => setShowManualHint(false)} /> : null}
    </section>
  );
}

export function InstallAppButton() {
  const { isInstalled, isBannerDismissed } = useSyncExternalStore(subscribe, getSnapshot);
  const [showPopover, setShowPopover] = useState(false);

  if (isInstalled || !isBannerDismissed) {
    return null;
  }

  const handleClick = async () => {
    const usedNativePrompt = await triggerNativeInstall();
    if (!usedNativePrompt) {
      setShowPopover((prev) => !prev);
    }
  };

  return (
    <div className="relative">
      <button
        type="button"
        onClick={handleClick}
        aria-label="Install app"
        className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/50 bg-emerald-500/10 px-2.5 py-1.5 text-xs font-semibold text-emerald-700 transition-colors hover:bg-emerald-500/20 dark:text-emerald-300"
      >
        <Download className="h-3.5 w-3.5" aria-hidden="true" />
        <span>Install</span>
      </button>

      {showPopover ? (
        <div
          role="dialog"
          aria-label="How to install HabitTracker"
          className="absolute right-0 z-40 mt-2 w-72 rounded-xl border border-slate-200 bg-white p-3 shadow-lg dark:border-slate-700 dark:bg-slate-900"
        >
          <p className="text-xs font-semibold text-slate-900 dark:text-white">
            Install HabitTracker
          </p>
          <ManualInstallHint onClose={() => setShowPopover(false)} />
        </div>
      ) : null}
    </div>
  );
}
