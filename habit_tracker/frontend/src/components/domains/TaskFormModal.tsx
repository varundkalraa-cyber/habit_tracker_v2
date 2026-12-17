import { useEffect, useState, type FormEvent } from "react";
import { ApiError } from "../../api/client";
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

function getTaskErrorBanner(error: unknown): { title: string; message: string } | null {
  if (!error) return null;
  if (error instanceof ApiError) {
    if (error.code === "DOMAIN_ARCHIVED") {
      return { title: "Domain is archived", message: error.message };
    }
    if (error.status === 422) {
      return { title: "Validation error", message: error.message };
    }
    return { title: "Request failed", message: error.message };
  }
  return { title: "Request failed", message: "Unable to save Task. Please try again." };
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
  const [isActive, setIsActive] = useState(true);
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setLocalError(null);
    if (mode === "edit" && initialTask) {
      setDescription(initialTask.description);
      setIsMvd(initialTask.is_mvd);
      setIsActive(initialTask.is_active);
    } else {
      setDescription("");
      setIsMvd(false);
      setIsActive(true);
    }
  }, [open, mode, initialTask]);

  const serverError = getTaskErrorBanner(error);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLocalError(null);

    const trimmedDescription = description.trim();
    if (!trimmedDescription) {
      setLocalError("Task description is required.");
      return;
    }

    if (mode === "edit" && initialTask) {
      await onSubmitEdit(initialTask.task_id, {
        description: trimmedDescription,
        is_mvd: isMvd,
        is_active: isActive,
      });
    } else {
      await onSubmitCreate({
        description: trimmedDescription,
        is_mvd: isMvd,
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

        <label className="flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-200">
          <input
            type="checkbox"
            checked={isMvd}
            onChange={(event) => setIsMvd(event.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-amber-600 focus:ring-amber-500"
          />
          MVD Task
        </label>

        {mode === "edit" ? (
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
