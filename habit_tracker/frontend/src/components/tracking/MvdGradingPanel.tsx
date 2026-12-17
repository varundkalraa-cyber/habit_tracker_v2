import { type FormEvent, useState } from "react";
import { Banner, Button } from "../ui";

export interface MvdGradingPanelProps {
  domainId: number;
  initialReason: string;
  consecutiveMvdWarning: boolean;
  isPending: boolean;
  onConfirm: (mvdReason: string) => void;
  onCancel: () => void;
}

export function MvdGradingPanel({
  domainId,
  initialReason,
  consecutiveMvdWarning,
  isPending,
  onConfirm,
  onCancel,
}: MvdGradingPanelProps) {
  const [mvdReasonDraft, setMvdReasonDraft] = useState(initialReason);
  const [mvdValidationError, setMvdValidationError] = useState<string | null>(null);

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const trimmedReason = mvdReasonDraft.trim();
    if (!trimmedReason) {
      setMvdValidationError("MVD Reason is required.");
      return;
    }
    setMvdValidationError(null);
    onConfirm(trimmedReason);
  };

  return (
    <section
      aria-label="MVD Mode"
      className="space-y-3 rounded-lg border border-amber-500/35 bg-amber-500/5 p-3 dark:bg-amber-500/10"
    >
      {consecutiveMvdWarning ? (
        <Banner tone="warning" title="Consecutive MVD Warning">
          Using MVD today will count as a 3rd consecutive MVD and reset your streak.
        </Banner>
      ) : null}

      <form onSubmit={handleSubmit} className="space-y-2.5">
        <div className="space-y-1">
          <label
            htmlFor={`mvd-reason-${domainId}`}
            className="block text-xs font-medium text-slate-800 dark:text-slate-200"
          >
            MVD Reason
          </label>
          <textarea
            id={`mvd-reason-${domainId}`}
            rows={2}
            maxLength={255}
            value={mvdReasonDraft}
            onChange={(event) => {
              setMvdReasonDraft(event.target.value);
              if (mvdValidationError) setMvdValidationError(null);
            }}
            placeholder="Why are you using Minimum Viable Day mode?"
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-amber-500 focus:outline-none focus:ring-2 focus:ring-amber-500/30 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        {mvdValidationError ? (
          <p role="alert" className="text-xs font-medium text-rose-700 dark:text-rose-300">
            {mvdValidationError}
          </p>
        ) : null}

        <div className="flex items-center justify-end gap-2">
          <Button type="button" variant="ghost" size="sm" onClick={onCancel}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" size="sm" disabled={isPending}>
            Confirm MVD
          </Button>
        </div>
      </form>
    </section>
  );
}
