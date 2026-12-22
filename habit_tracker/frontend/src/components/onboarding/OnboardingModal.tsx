import {
  AlertTriangle,
  ArrowRight,
  CalendarDays,
  Check,
  CheckSquare,
  Crown,
  Flame,
  Layers,
  Lock,
  PauseCircle,
  RotateCcw,
  Shield,
  Sparkles,
  X,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Button } from "../ui";

export const ONBOARDING_SEEN_STORAGE_KEY = "habit_tracker_onboarding_seen";

interface GuideStep {
  id: string;
  badge: string;
  title: string;
  alexanderQuote: string;
  visual: ReactNode;
  takeaways: string[];
}

const GUIDE_STEPS: GuideStep[] = [
  {
    id: "domains",
    badge: "Foundations",
    title: "Carve Your Domains",
    alexanderQuote:
      "You don't sculpt a masterpiece all at once — you carve a few clear Domains every day. Start with up to 3 Primary Domains.",
    visual: (
      <div className="space-y-2.5">
        <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 p-3">
          <div className="mb-2 flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-800 dark:text-amber-300">
              <Crown className="h-3.5 w-3.5" aria-hidden="true" />
              Primary Domains (max 3 active)
            </span>
            <span className="rounded-full bg-amber-500/20 px-2 py-0.5 text-[11px] font-semibold text-amber-900 dark:text-amber-200">
              Shown First
            </span>
          </div>
          <div className="grid grid-cols-3 gap-1.5 text-center text-xs font-medium">
            <div className="rounded-lg bg-white/90 px-2 py-1.5 text-slate-800 shadow-2xs dark:bg-slate-900/90 dark:text-slate-100">
              Coding
              <span className="block text-[10px] text-emerald-600 dark:text-emerald-400">
                Min: 2
              </span>
            </div>
            <div className="rounded-lg bg-white/90 px-2 py-1.5 text-slate-800 shadow-2xs dark:bg-slate-900/90 dark:text-slate-100">
              Fitness
              <span className="block text-[10px] text-emerald-600 dark:text-emerald-400">
                Min: 1
              </span>
            </div>
            <div className="rounded-lg bg-white/90 px-2 py-1.5 text-slate-800 shadow-2xs dark:bg-slate-900/90 dark:text-slate-100">
              Study
              <span className="block text-[10px] text-emerald-600 dark:text-emerald-400">
                Min: 2
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-950/70">
          <span className="inline-flex items-center gap-1.5 font-medium text-slate-700 dark:text-slate-200">
            <Layers className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            Secondary Domains (unlimited)
          </span>
          <span className="text-[11px] text-slate-500 dark:text-slate-400">
            Identical grading, MVD &amp; Streak rules
          </span>
        </div>
      </div>
    ),
    takeaways: [
      "Primary Domains require a daily Minimum of at least 1 Task; Secondary Domains allow 0 if you don't need a task every day.",
      "Primary Domains (capped at 3 active) appear first on Today and History; Secondary Domains sit right below.",
      "Archiving a Domain keeps its history intact and frees its name for reuse.",
    ],
  },
  {
    id: "tasks-and-logs",
    badge: "Daily Workflow",
    title: "Log First, Grade When Ready",
    alexanderQuote:
      "Checking off a Task saves a Daily Log draft immediately — it never grades your Domain early. Take all day, then press Grade.",
    visual: (
      <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/70">
        <div className="mb-2 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-900 dark:text-white">
            Coding · Minimum: 2
          </span>
          <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
            2 / 2 Met → Ready to Grade
          </span>
        </div>
        <div className="space-y-1.5 text-xs">
          <div className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5 dark:bg-slate-900">
            <span className="inline-flex items-center gap-2 text-slate-800 dark:text-slate-100">
              <span className="flex h-4 w-4 items-center justify-center rounded bg-emerald-500 text-white">
                <Check className="h-3 w-3" aria-hidden="true" />
              </span>
              Deep work 60 min
            </span>
            <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-300">
              MVD Task
            </span>
          </div>
          <div className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5 dark:bg-slate-900">
            <span className="inline-flex items-center gap-2 text-slate-800 dark:text-slate-100">
              <span className="flex h-4 w-4 items-center justify-center rounded bg-emerald-500 text-white">
                <Check className="h-3 w-3" aria-hidden="true" />
              </span>
              Solve 2 practice problems
            </span>
            <span className="text-[10px] text-emerald-600 dark:text-emerald-400">
              Daily Log saved
            </span>
          </div>
          <div className="flex items-center justify-between rounded-lg bg-white/60 px-2.5 py-1.5 text-slate-500 dark:bg-slate-900/60 dark:text-slate-400">
            <span className="inline-flex items-center gap-2">
              <span className="h-4 w-4 rounded border border-slate-300 dark:border-slate-700" />
              Review notes
            </span>
            <span className="text-[10px]">Optional</span>
          </div>
        </div>
      </div>
    ),
    takeaways: [
      "Add Tasks anytime from Domains, Today, or History (+ Add Task).",
      "Daily Logs save your checked Tasks and optional notes as a draft without locking your Domain Result.",
      "You can re-grade a Domain anytime if you finish more Tasks later in the day.",
    ],
  },
  {
    id: "per-domain-streaks",
    badge: "Independent Streaks",
    title: "Streaks Are Per-Domain, Not Global",
    alexanderQuote:
      "Your Streak is NOT shared across all Domains! Missing Fitness will never touch your Coding Streak — every Domain fights its own battle.",
    visual: (
      <div className="space-y-1.5 text-xs">
        <div className="flex items-center justify-between rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2">
          <div className="flex items-center gap-2 font-semibold text-slate-900 dark:text-white">
            <Flame className="h-4 w-4 text-orange-500" aria-hidden="true" />
            <span>Coding</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="rounded-md bg-emerald-600 px-2 py-0.5 text-[10px] font-bold text-white">
              WIN
            </span>
            <span className="font-semibold text-emerald-700 dark:text-emerald-300">
              12-day Streak (+1)
            </span>
          </div>
        </div>

        <div className="flex items-center justify-between rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2">
          <div className="flex items-center gap-2 font-semibold text-slate-900 dark:text-white">
            <PauseCircle className="h-4 w-4 text-amber-500" aria-hidden="true" />
            <span>Fitness</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="rounded-md bg-amber-500 px-2 py-0.5 text-[10px] font-bold text-slate-950">
              MVD
            </span>
            <span className="font-semibold text-amber-800 dark:text-amber-300">
              7-day Streak (Paused)
            </span>
          </div>
        </div>

        <div className="flex items-center justify-between rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2">
          <div className="flex items-center gap-2 font-semibold text-slate-900 dark:text-white">
            <PauseCircle className="h-4 w-4 text-rose-500" aria-hidden="true" />
            <span>Study</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="rounded-md bg-rose-600 px-2 py-0.5 text-[10px] font-bold text-white">
              LOSS
            </span>
            <span className="font-semibold text-rose-700 dark:text-rose-300">
              4-day Streak (Paused)
            </span>
          </div>
        </div>
      </div>
    ),
    takeaways: [
      "Only WIN increments a Domain's Streak (+1). MVD and isolated LOSS outcomes pause without adding.",
      "Each Domain is evaluated independently up to its Evaluation Cutoff (today if graded today, otherwise yesterday).",
      "Any Unlogged Day before the Evaluation Cutoff is treated as a LOSS for that Domain.",
    ],
  },
  {
    id: "streak-reset-rules",
    badge: "4-Day Window",
    title: "How Streaks Pause vs. Reset",
    alexanderQuote:
      "One rough day won't shatter your statue. Only TWO things can ever reset a Domain's Streak back to zero.",
    visual: (
      <div className="grid gap-2 sm:grid-cols-2">
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3">
          <p className="mb-1.5 inline-flex items-center gap-1.5 text-xs font-bold text-emerald-800 dark:text-emerald-300">
            <Shield className="h-3.5 w-3.5" aria-hidden="true" />
            Pauses (Safe)
          </p>
          <ul className="space-y-1 text-[11px] text-slate-700 dark:text-slate-200">
            <li>• 1 isolated LOSS</li>
            <li>• 1 MVD (or 2 in a row + Warning)</li>
            <li>• 1 LOSS + 1 MVD in 4 days</li>
          </ul>
          <p className="mt-2 rounded bg-white/70 px-2 py-1 text-[10px] font-medium text-emerald-800 dark:bg-slate-900/70 dark:text-emerald-300">
            LOSS &amp; MVD are never combined!
          </p>
        </div>

        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-3">
          <p className="mb-1.5 inline-flex items-center gap-1.5 text-xs font-bold text-rose-700 dark:text-rose-300">
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Resets Streak to 0
          </p>
          <div className="space-y-2 text-[11px] text-slate-700 dark:text-slate-200">
            <div>
              <span className="font-semibold text-rose-700 dark:text-rose-300">
                1. 2+ LOSS in a 4-Day Window
              </span>
              <div className="mt-1 grid grid-cols-4 gap-1 text-center text-[9px] font-bold">
                <span className="rounded bg-emerald-500/20 py-0.5 text-emerald-700 dark:text-emerald-300">
                  WIN
                </span>
                <span className="rounded bg-rose-500/25 py-0.5 text-rose-700 dark:text-rose-300">
                  LOSS
                </span>
                <span className="rounded bg-emerald-500/20 py-0.5 text-emerald-700 dark:text-emerald-300">
                  WIN
                </span>
                <span className="rounded bg-rose-600 py-0.5 text-white">LOSS</span>
              </div>
            </div>
            <div>
              <span className="font-semibold text-rose-700 dark:text-rose-300">
                2. 3 consecutive MVD days
              </span>
              <span className="block text-[10px] text-slate-500 dark:text-slate-400">
                Even across weeks (Sun → Mon → Tue)
              </span>
            </div>
          </div>
        </div>
      </div>
    ),
    takeaways: [
      "A single LOSS pauses your Streak — bounce back with WINs so you don't hit a 2nd LOSS inside 4 calendar days.",
      "LOSS and MVD are tracked separately: 1 LOSS + 1 MVD inside a 4-Day Window will NOT reset your Streak.",
      "Watch for Warning banners on your Domain cards when you're one step away from a reset.",
    ],
  },
  {
    id: "mvd-rules",
    badge: "MVD Recovery",
    title: "MVD: Minimum Viable Day",
    alexanderQuote:
      "Sick, traveling, or slammed? Activate MVD on just that Domain — finish every MVD Task, write your MVD Reason, and hold the line.",
    visual: (
      <div className="space-y-2.5">
        <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 p-3">
          <div className="mb-2 flex items-center justify-between text-xs font-semibold text-amber-900 dark:text-amber-200">
            <span className="inline-flex items-center gap-1.5">
              <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
              Weekly MVD Limit (Mon–Sun per Domain)
            </span>
            <span>2 / week max</span>
          </div>
          <div className="grid grid-cols-3 gap-1.5 text-center text-[11px] font-semibold">
            <div className="rounded-lg bg-amber-500/25 py-1.5 text-amber-900 dark:text-amber-200">
              MVD #1
              <span className="block text-[10px] font-normal">Streak Paused</span>
            </div>
            <div className="rounded-lg bg-amber-500/25 py-1.5 text-amber-900 dark:text-amber-200">
              MVD #2
              <span className="block text-[10px] font-normal">Weekly Cap Hit</span>
            </div>
            <div className="rounded-lg border border-dashed border-slate-300 bg-white/70 py-1.5 text-slate-500 dark:border-slate-700 dark:bg-slate-900/70 dark:text-slate-400">
              <span className="inline-flex items-center gap-1">
                <Lock className="h-3 w-3" aria-hidden="true" />
                3rd Blocked
              </span>
              <span className="block text-[10px] font-normal">Grade Normally</span>
            </div>
          </div>
        </div>

        <div className="flex items-start gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-700 dark:border-slate-800 dark:bg-slate-950/70 dark:text-slate-300">
          <AlertTriangle
            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500"
            aria-hidden="true"
          />
          <span>
            <strong>Consecutive MVD Rule:</strong> 2 MVDs in a row triggers a{" "}
            <strong>Warning</strong>; a 3rd consecutive calendar-day MVD (even Sun → Mon → Tue)
            resets that Domain&apos;s Streak to 0.
          </span>
        </div>
      </div>
    ),
    takeaways: [
      "MVD is per-Domain: you can WIN Coding and use MVD on Fitness on the exact same date.",
      "To earn MVD, you must complete EVERY active MVD Task for that Domain AND enter a mandatory MVD Reason (missing even 1 grades as LOSS).",
      "Weekly MVD Limit: hard cap of 2 MVDs per Monday–Sunday calendar week per Domain.",
    ],
  },
  {
    id: "daily-ritual",
    badge: "Ready to Begin",
    title: "Your Daily Sculpting Ritual",
    alexanderQuote:
      "First, create your Domains and Tasks on the Domains page. Once you have active Domains, Today becomes your daily command center!",
    visual: (
      <div className="space-y-2 text-xs">
        {[
          {
            step: "1",
            title: "Create Domains & Tasks",
            detail: "Pick up to 3 Primary Domains, set each Minimum, and tag your MVD Tasks.",
            icon: Layers,
          },
          {
            step: "2",
            title: "Check off Daily Logs",
            detail: "Log progress through the day on Today with optional task & Day notes.",
            icon: CheckSquare,
          },
          {
            step: "3",
            title: "Grade & Protect Your Streaks",
            detail: "Hit Grade for WIN/LOSS or use MVD on rough days — track History anytime.",
            icon: Sparkles,
          },
        ].map(({ step, title, detail, icon: Icon }) => (
          <div
            key={step}
            className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 dark:border-slate-800 dark:bg-slate-950/70"
          >
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-emerald-600 text-xs font-bold text-white dark:bg-emerald-500 dark:text-slate-950">
              {step}
            </div>
            <div className="min-w-0 flex-1">
              <p className="font-semibold text-slate-900 dark:text-white">{title}</p>
              <p className="text-[11px] text-slate-600 dark:text-slate-400">{detail}</p>
            </div>
            <Icon className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
          </div>
        ))}
      </div>
    ),
    takeaways: [
      "You can reopen Alexander's Guide anytime from the ? Guide button in the top bar.",
      "Consistency beats perfection — protect your Streaks and keep sculpting every day.",
    ],
  },
];

export interface OnboardingModalProps {
  open: boolean;
  onClose: () => void;
}

export function OnboardingModal({ open, onClose }: OnboardingModalProps) {
  const [stepIndex, setStepIndex] = useState(0);

  useEffect(() => {
    if (open) {
      setStepIndex(0);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      } else if (event.key === "ArrowRight") {
        setStepIndex((prev) => Math.min(GUIDE_STEPS.length - 1, prev + 1));
      } else if (event.key === "ArrowLeft") {
        setStepIndex((prev) => Math.max(0, prev - 1));
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  if (!open) {
    return null;
  }

  const currentStep = GUIDE_STEPS[stepIndex];
  const isFirstStep = stepIndex === 0;
  const isLastStep = stepIndex === GUIDE_STEPS.length - 1;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-3 backdrop-blur-xs sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="onboarding-modal-title"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl sm:p-6 dark:border-slate-800 dark:bg-slate-900">
        {/* Top bar + Duolingo-style segmented progress bar */}
        <div className="mb-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-bold tracking-wide text-amber-800 uppercase dark:text-amber-300">
                {currentStep.badge}
              </span>
              <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Step {stepIndex + 1} of {GUIDE_STEPS.length}
              </span>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close guide"
              className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          <div className="grid grid-cols-6 gap-1.5" aria-label="Guide steps">
            {GUIDE_STEPS.map((step, index) => {
              const isCompleted = index < stepIndex;
              const isActive = index === stepIndex;
              return (
                <button
                  key={step.id}
                  type="button"
                  aria-label={`Step ${index + 1}: ${step.title}`}
                  aria-current={isActive ? "step" : undefined}
                  onClick={() => setStepIndex(index)}
                  className={`h-2 rounded-full transition-all ${
                    isActive
                      ? "bg-amber-500 dark:bg-amber-400"
                      : isCompleted
                        ? "bg-emerald-500 dark:bg-emerald-400"
                        : "bg-slate-200 hover:bg-slate-300 dark:bg-slate-800 dark:hover:bg-slate-700"
                  }`}
                />
              );
            })}
          </div>
        </div>

        {/* Title */}
        <h2
          id="onboarding-modal-title"
          className="text-xl font-bold tracking-tight text-slate-900 dark:text-white"
        >
          {currentStep.title}
        </h2>

        {/* Alexander Mascot Speech Bubble */}
        <div className="mt-3 flex items-start gap-3">
          <div className="shrink-0 text-center">
            <img
              src="/icons/icon-192.png"
              alt="Alexander"
              className="h-14 w-14 rounded-2xl object-cover ring-2 ring-amber-400/70 shadow-md"
            />
            <span className="mt-1 block text-[10px] font-bold tracking-wider text-amber-700 uppercase dark:text-amber-300">
              Alexander
            </span>
          </div>
          <div className="relative flex-1 rounded-2xl rounded-tl-sm border border-amber-500/25 bg-gradient-to-br from-amber-500/10 via-slate-50 to-white p-3.5 text-sm leading-relaxed text-slate-800 shadow-2xs dark:from-amber-500/10 dark:via-slate-900 dark:to-slate-950 dark:text-slate-100">
            {currentStep.alexanderQuote}
          </div>
        </div>

        {/* Rich Visual Diagram */}
        <div className="mt-4">{currentStep.visual}</div>

        {/* Concise Key Rules */}
        <ul className="mt-4 space-y-1.5 rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-300">
          {currentStep.takeaways.map((item) => (
            <li key={item} className="flex items-start gap-2">
              <span
                aria-hidden="true"
                className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500 dark:bg-amber-400"
              />
              <span>{item}</span>
            </li>
          ))}
        </ul>

        {/* Footer Controls */}
        <div className="mt-5 flex items-center justify-between gap-2 border-t border-slate-200 pt-4 dark:border-slate-800">
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            Skip
          </Button>

          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={isFirstStep}
              onClick={() => setStepIndex((prev) => Math.max(0, prev - 1))}
            >
              Back
            </Button>
            {isLastStep ? (
              <Button type="button" variant="primary" size="sm" onClick={onClose}>
                <span>Start Sculpting</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            ) : (
              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={() =>
                  setStepIndex((prev) => Math.min(GUIDE_STEPS.length - 1, prev + 1))
                }
              >
                <span>Next</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
