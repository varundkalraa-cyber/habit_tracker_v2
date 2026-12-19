import { CheckSquare, Flame, Layers, ShieldAlert, X, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "../ui";

export const ONBOARDING_SEEN_STORAGE_KEY = "habit_tracker_onboarding_seen";

interface OnboardingStep {
  title: string;
  description: string;
  highlights: string[];
  icon: LucideIcon;
  accentClass: string;
}

const ONBOARDING_STEPS: OnboardingStep[] = [
  {
    title: "Welcome & Domains",
    description:
      "Organize your daily habits into up to 3 Primary Domains and unlimited Secondary Domains, each with a daily Minimum required to earn a WIN.",
    highlights: [
      "Primary Domains (max 3 active) appear first in Today and History.",
      "Secondary Domains follow the exact same grading, MVD, and Streak rules.",
      "Each Domain defines a daily Minimum of completed active Tasks for a WIN.",
    ],
    icon: Layers,
    accentClass:
      "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-300",
  },
  {
    title: "Tasks & Daily Logs",
    description:
      "Add Tasks right from Today, History, or Domains. Checking off a Task saves a Daily Log draft immediately without prematurely grading your day.",
    highlights: [
      "Use + Add Task directly on Today or any past History day.",
      "Attach optional per-task notes and overall Day notes as you go.",
      "Take your time checking items off before finalizing your Domain Result.",
    ],
    icon: CheckSquare,
    accentClass:
      "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  },
  {
    title: "Grading & Streaks",
    description:
      "Click Grade when you're done. Only WIN grows your Streak; 2 or more LOSS outcomes in a rolling 4-Day Window resets your Streak to zero.",
    highlights: [
      "Normal grading compares completed active Tasks against your Domain Minimum.",
      "Re-grade anytime if you check or uncheck Tasks afterward.",
      "Unlogged Days before your Evaluation Cutoff count as LOSS.",
    ],
    icon: Flame,
    accentClass:
      "border-orange-500/30 bg-orange-500/10 text-orange-700 dark:text-orange-300",
  },
  {
    title: "MVD (Minimum Viable Day)",
    description:
      "Tough day? Mark key Tasks as MVD Tasks, check them all off, write your MVD Reason, and confirm MVD to pause your Streak instead of breaking it.",
    highlights: [
      "All active MVD Tasks must be checked, or submitting MVD grades the day as LOSS.",
      "Weekly MVD Limit: up to 2 MVDs per Monday–Sunday calendar week per Domain.",
      "3 consecutive calendar-day MVDs resets your Streak to zero.",
    ],
    icon: ShieldAlert,
    accentClass:
      "border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300",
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
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  if (!open) {
    return null;
  }

  const currentStep = ONBOARDING_STEPS[stepIndex];
  const StepIcon = currentStep.icon;
  const isFirstStep = stepIndex === 0;
  const isLastStep = stepIndex === ONBOARDING_STEPS.length - 1;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="onboarding-modal-title"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4 flex items-center justify-between gap-2">
          <span className="text-xs font-semibold tracking-wider text-slate-500 uppercase dark:text-slate-400">
            Quick Guide · Step {stepIndex + 1} of {ONBOARDING_STEPS.length}
          </span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close guide"
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="space-y-4">
          <div className="flex items-start gap-3">
            <div
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${currentStep.accentClass}`}
            >
              <StepIcon className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <h2
                id="onboarding-modal-title"
                className="text-lg font-semibold text-slate-900 dark:text-white"
              >
                {currentStep.title}
              </h2>
              <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
                {currentStep.description}
              </p>
            </div>
          </div>

          <ul className="space-y-2 rounded-xl border border-slate-200 bg-slate-50/80 p-3.5 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-300">
            {currentStep.highlights.map((item) => (
              <li key={item} className="flex items-start gap-2">
                <span
                  aria-hidden="true"
                  className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500"
                />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Clickable step indicator dots */}
        <div
          className="mt-5 flex items-center justify-center gap-2"
          aria-label="Guide steps"
        >
          {ONBOARDING_STEPS.map((step, index) => {
            const isActive = index === stepIndex;
            return (
              <button
                key={step.title}
                type="button"
                aria-label={`Step ${index + 1}: ${step.title}`}
                aria-current={isActive ? "step" : undefined}
                onClick={() => setStepIndex(index)}
                className={`h-2.5 rounded-full transition-all ${
                  isActive
                    ? "w-6 bg-emerald-600 dark:bg-emerald-400"
                    : "w-2.5 bg-slate-300 hover:bg-slate-400 dark:bg-slate-700 dark:hover:bg-slate-600"
                }`}
              />
            );
          })}
        </div>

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
                Done
              </Button>
            ) : (
              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={() =>
                  setStepIndex((prev) => Math.min(ONBOARDING_STEPS.length - 1, prev + 1))
                }
              >
                Next
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
