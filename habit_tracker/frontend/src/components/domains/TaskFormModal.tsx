import { CalendarClock, Repeat } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { formatApiErrorBanner } from "../../api/errors";
import type { TaskCreate, TaskResponse, TaskUpdate } from "../../api/types";
import { Banner, Button, Modal } from "../ui";

export interface TaskFormModalProps {
  open: boolean;
  mode: "create" | "edit";
  initialTask?: TaskResponse | null;
  isSubmitting: boolean;
  error: unknown;
  onClose: () => void;
  onSubmitCreate: (payload: TaskCreate) => Promise<void> | void;
  onSubmitEdit: (taskId: number, payload: TaskUpdate) => Promise<void> | void;
}

export function TaskFormModal({
  open,
  mode,
  initialTask,
  isSubmitting,
  error,
  onClose,
  onSubmitCreate,
  onSubmitEdit,
}: TaskFormModalProps) {
  const [description, setDescription] = useState("");
  const [isMvd, setIsMvd] = useState(false);
  const [isRecurring, setIsRecurring] = useState(true);
  const [isActive, setIsActive] = useState(true);
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setLocalError(null);
    if (mode === "edit" && initialTask) {
      setDescription(initialTask.description);
      setIsMvd(initialTask.is_mvd);
      setIsRecurring(initialTask.is_recurring ?? true);
      setIsActive(initialTask.is_active);
    } else {
      setDescription("");
      setIsMvd(false);
      setIsRecurring(true);
      setIsActive(true);
    }
  }, [open, mode, initialTask]);

  const serverError = formatApiErrorBanner(error, "Unable to save Task. Please try again.");

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLocalError(null);

    const trimmedDescription = description.trim();
    if (!trimmedDescription) {
      setLocalError("Task description is required.");
      return;
    }

    if (mode === "edit" && initialTask) {
      const payload: TaskUpdate = {
        description: trimmedDescription,
        is_mvd: isMvd,
        is_recurring: isRecurring,
      };
      if (isRecurring) {
        payload.is_active = isActive;
      } else if (!initialTask.is_active) {
        payload.is_active = true;
      }
      await onSubmitEdit(initialTask.task_id, payload);
    } else {
      await onSubmitCreate({
        description: trimmedDescription,
        is_mvd: isMvd,
        is_recurring: isRecurring,
      });
    }
  };

  return (
    <Modal open={open} title={mode === "edit" ? "Edit Task" : "New Task"} onClose={onClose}>
      {localError ? (
        <Banner tone="error" title="Validation error" className="mb-4">
          {localError}
        </Banner>
      ) : serverError ? (
        <Banner tone="error" title={serverError.title} className="mb-4">
          {serverError.message}
        </Banner>
      ) : null}

      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <div>
          <label
            htmlFor="task-description"
            className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200"
          >
            Task Description
          </label>
          <input
            id="task-description"
            name="description"
            type="text"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="e.g. Solve 1 algorithm problem"
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
        </div>

        <div className="space-y-1.5">
          <span className="block text-sm font-medium text-slate-700 dark:text-slate-200">
            Schedule
          </span>
          <div
            role="radiogroup"
            aria-label="Task schedule"
            className="grid grid-cols-2 gap-2"
          >
            <button
              type="button"
              role="radio"
              aria-checked={isRecurring}
              onClick={() => setIsRecurring(true)}
              className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
                isRecurring
                  ? "border-emerald-500 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                  : "border-slate-300 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300 dark:hover:bg-slate-900"
              }`}
            >
              <Repeat className="h-3.5 w-3.5" aria-hidden="true" />
              Recurring (Daily)
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={!isRecurring}
              onClick={() => setIsRecurring(false)}
              className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
                !isRecurring
                  ? "border-emerald-500 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                  : "border-slate-300 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300 dark:hover:bg-slate-900"
              }`}
            >
              <CalendarClock className="h-3.5 w-3.5" aria-hidden="true" />
              One-off (Single day)
            </button>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {isRecurring
              ? "Repeats automatically on every day going forward."
              : "Shows only on this day and clears automatically tomorrow."}
          </p>
        </div>

        <label className="flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-200">
          <input
            type="checkbox"
            checked={isMvd}
            onChange={(event) => setIsMvd(event.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-amber-600 focus:ring-amber-500"
          />
          MVD Task
        </label>

        {mode === "edit" && isRecurring ? (
          <label className="flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-200">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(event) => setIsActive(event.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
            />
            Active Task
          </label>
        ) : null}

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Saving..." : mode === "edit" ? "Save Changes" : "Create Task"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
