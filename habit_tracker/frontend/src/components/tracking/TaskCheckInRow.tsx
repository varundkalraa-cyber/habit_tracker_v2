import { MessageSquare } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import type { DayTaskView } from "../../api/types";
import { Badge, Button } from "../ui";

export interface TaskCheckInRowProps {
  domainId: number;
  task: DayTaskView;
  disabled: boolean;
  isFeedbackOpen: boolean;
  isSaving: boolean;
  onToggle: (task: DayTaskView) => void;
  onToggleFeedback: (task: DayTaskView) => void;
  onSaveFeedback: (task: DayTaskView, feedback: string | null) => void;
  onCancelFeedback: () => void;
}

export function TaskCheckInRow({
  domainId,
  task,
  disabled,
  isFeedbackOpen,
  isSaving,
  onToggle,
  onToggleFeedback,
  onSaveFeedback,
  onCancelFeedback,
}: TaskCheckInRowProps) {
  const [feedbackDraft, setFeedbackDraft] = useState(task.feedback ?? "");

  useEffect(() => {
    if (isFeedbackOpen) {
      setFeedbackDraft(task.feedback ?? "");
    }
  }, [isFeedbackOpen, task.feedback]);

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = feedbackDraft.trim();
    onSaveFeedback(task, trimmed.length > 0 ? trimmed : null);
  };

  return (
    <li className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-950/60">
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2.5">
          <input
            type="checkbox"
            id={`task-${domainId}-${task.task_id}`}
            checked={task.completed === true}
            disabled={disabled}
            onChange={() => onToggle(task)}
            className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500 dark:border-slate-600 dark:bg-slate-900"
          />
          <label
            htmlFor={`task-${domainId}-${task.task_id}`}
            className={`text-sm ${
              task.completed
                ? "text-slate-500 line-through dark:text-slate-400"
                : "text-slate-800 dark:text-slate-100"
            }`}
          >
            {task.description}
          </label>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          {task.is_recurring === false ? <Badge variant="neutral">One-off</Badge> : null}
          {task.is_mvd ? <Badge variant="mvd">MVD</Badge> : null}
          {!task.is_active ? <Badge variant="inactive">Inactive</Badge> : null}
          {!disabled ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              aria-expanded={isFeedbackOpen}
              aria-label={
                task.feedback
                  ? `Edit note for ${task.description}`
                  : `Add note for ${task.description}`
              }
              onClick={() => onToggleFeedback(task)}
            >
              <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="sr-only sm:not-sr-only">Note</span>
            </Button>
          ) : null}
        </div>
      </div>

      {!isFeedbackOpen && task.feedback ? (
        <p className="pl-6 text-xs text-slate-600 dark:text-slate-400">{task.feedback}</p>
      ) : null}

      {isFeedbackOpen ? (
        <form onSubmit={handleSubmit} className="space-y-2 pl-6 pt-1">
          <label htmlFor={`task-feedback-${domainId}-${task.task_id}`} className="sr-only">
            Task note
          </label>
          <input
            id={`task-feedback-${domainId}-${task.task_id}`}
            type="text"
            maxLength={200}
            value={feedbackDraft}
            onChange={(event) => setFeedbackDraft(event.target.value)}
            placeholder="Optional feedback (max 200 chars)..."
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          />
          <div className="flex items-center justify-end gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={onCancelFeedback}>
              Cancel
            </Button>
            <Button type="submit" variant="secondary" size="sm" disabled={isSaving}>
              Save Note
            </Button>
          </div>
        </form>
      ) : null}
    </li>
  );
}
