import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BarChart3, Flame, MessageSquare, ShieldAlert } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { formatApiErrorBanner } from "../../api/errors";
import { queryKeys } from "../../api/queryKeys";
import { gradeDomainDay, upsertDailyLog } from "../../api/tracking";
import type {
  DailyLogResponse,
  DayDetailResponse,
  DayDomainView,
  DayTaskView,
  DomainAnalyticsResponse,
  DomainGradeRequest,
  DomainResultResponse,
} from "../../api/types";
import { Badge, Banner, Button, StatusBadge } from "../ui";

export interface DomainCheckInCardProps {
  date: string;
  domain: DayDomainView;
  analytics?: DomainAnalyticsResponse | null;
  isReadOnly?: boolean;
}

interface DailyLogMutationInput {
  taskId: number;
  completed: boolean;
  feedback: string | null;
  isCheckboxToggle: boolean;
}

function patchDayTaskInCache(
  day: DayDetailResponse | undefined,
  domainId: number,
  taskId: number,
  patch: Pick<DayTaskView, "completed" | "feedback">
): DayDetailResponse | undefined {
  if (!day) return day;
  return {
    ...day,
    domains: day.domains.map((item) =>
      item.domain_id !== domainId
        ? item
        : {
            ...item,
            tasks: item.tasks.map((task) =>
              task.task_id !== taskId
                ? task
                : { ...task, completed: patch.completed, feedback: patch.feedback }
            ),
          }
    ),
  };
}

export function DomainCheckInCard({
  date,
  domain,
  analytics = null,
  isReadOnly,
}: DomainCheckInCardProps) {
  const queryClient = useQueryClient();
  const effectiveReadOnly = isReadOnly ?? !domain.is_active;

  const [logError, setLogError] = useState<unknown>(null);
  const [gradeError, setGradeError] = useState<unknown>(null);
  const [logsChangedSinceGrade, setLogsChangedSinceGrade] = useState(false);

  const [openFeedbackTaskId, setOpenFeedbackTaskId] = useState<number | null>(null);
  const [feedbackDraft, setFeedbackDraft] = useState("");

  const [isMvdOpen, setIsMvdOpen] = useState(false);
  const [mvdReasonDraft, setMvdReasonDraft] = useState("");
  const [mvdValidationError, setMvdValidationError] = useState<string | null>(null);

  useEffect(() => {
    setLogError(null);
    setGradeError(null);
    setLogsChangedSinceGrade(false);
    setOpenFeedbackTaskId(null);
    setIsMvdOpen(false);
    setMvdValidationError(null);
  }, [date]);

  const dailyLogMutation = useMutation<
    DailyLogResponse,
    unknown,
    DailyLogMutationInput,
    { previousDay: DayDetailResponse | undefined; previousStale: boolean }
  >({
    mutationFn: ({ taskId, completed, feedback }) =>
      upsertDailyLog(taskId, date, { completed, feedback }),
    onMutate: async ({ taskId, completed, feedback, isCheckboxToggle }) => {
      setLogError(null);
      const dayKey = queryKeys.day(date);
      await queryClient.cancelQueries({ queryKey: dayKey });
      const previousDay = queryClient.getQueryData<DayDetailResponse>(dayKey);
      const previousStale = logsChangedSinceGrade;
      queryClient.setQueryData<DayDetailResponse>(dayKey, (current) =>
        patchDayTaskInCache(current, domain.domain_id, taskId, { completed, feedback })
      );
      if (isCheckboxToggle && domain.result !== null) {
        setLogsChangedSinceGrade(true);
      }
      return { previousDay, previousStale };
    },
    onError: (error, _variables, context) => {
      if (context?.previousDay) {
        queryClient.setQueryData(queryKeys.day(date), context.previousDay);
      }
      if (context) {
        setLogsChangedSinceGrade(context.previousStale);
      }
      setLogError(error);
    },
    onSuccess: (saved) => {
      queryClient.setQueryData<DayDetailResponse>(queryKeys.day(date), (current) =>
        patchDayTaskInCache(current, domain.domain_id, saved.task_id, {
          completed: saved.completed,
          feedback: saved.feedback,
        })
      );
    },
  });

  const gradeMutation = useMutation<DomainResultResponse, unknown, DomainGradeRequest>({
    mutationFn: (payload) => gradeDomainDay(date, domain.domain_id, payload),
    onMutate: () => {
      setGradeError(null);
    },
    onError: (error) => {
      setGradeError(error);
    },
    onSuccess: async () => {
      setLogsChangedSinceGrade(false);
      setIsMvdOpen(false);
      setMvdValidationError(null);
      setGradeError(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.dashboard(date) }),
        queryClient.invalidateQueries({ queryKey: queryKeys.day(date) }),
        queryClient.invalidateQueries({ queryKey: ["domain", domain.domain_id] }),
      ]);
    },
  });

  const handleToggleTask = (task: DayTaskView) => {
    if (effectiveReadOnly || !task.is_active) return;
    dailyLogMutation.mutate({
      taskId: task.task_id,
      completed: !(task.completed === true),
      feedback: task.feedback,
      isCheckboxToggle: true,
    });
  };

  const handleOpenFeedback = (task: DayTaskView) => {
    if (openFeedbackTaskId === task.task_id) {
      setOpenFeedbackTaskId(null);
      return;
    }
    setOpenFeedbackTaskId(task.task_id);
    setFeedbackDraft(task.feedback ?? "");
  };

  const handleSaveFeedback = (event: FormEvent, task: DayTaskView) => {
    event.preventDefault();
    const trimmed = feedbackDraft.trim();
    dailyLogMutation.mutate(
      {
        taskId: task.task_id,
        completed: Boolean(task.completed),
        feedback: trimmed.length > 0 ? trimmed : null,
        isCheckboxToggle: false,
      },
      {
        onSuccess: () => {
          setOpenFeedbackTaskId(null);
        },
      }
    );
  };

  const handleNormalGrade = () => {
    if (effectiveReadOnly) return;
    gradeMutation.mutate({
      mvd_status: false,
      mvd_reason: null,
    });
  };

  const handleToggleMvdPanel = () => {
    if (isMvdOpen) {
      setIsMvdOpen(false);
      setMvdValidationError(null);
      return;
    }
    setMvdReasonDraft(domain.result?.mvd_reason ?? "");
    setMvdValidationError(null);
    setGradeError(null);
    setIsMvdOpen(true);
  };

  const handleConfirmMvd = (event: FormEvent) => {
    event.preventDefault();
    const trimmedReason = mvdReasonDraft.trim();
    if (!trimmedReason) {
      setMvdValidationError("MVD Reason is required.");
      return;
    }
    setMvdValidationError(null);
    gradeMutation.mutate({
      mvd_status: true,
      mvd_reason: trimmedReason,
    });
  };

  const activeTasks = domain.tasks.filter((task) => task.is_active);
  const activeMvdTasks = activeTasks.filter((task) => task.is_mvd);
  const completedActiveCount = activeTasks.filter((task) => task.completed === true).length;
  const remainingForWin = Math.max(0, domain.minimum - completedActiveCount);

  const progressText =
    remainingForWin > 0
      ? `${completedActiveCount} / ${domain.minimum} tasks — ${remainingForWin} more for WIN`
      : `${completedActiveCount} / ${domain.minimum} tasks — Minimum met for WIN`;

  const currentStatus = domain.result?.status ?? null;
  const savedMvdReason = domain.result?.mvd_reason ?? null;

  const hasActiveMvdTasks = activeMvdTasks.length > 0;
  const isExistingMvdDay = currentStatus === "MVD";
  const weeklyMvdExhausted =
    analytics !== null && analytics.remaining_mvd_this_week === 0 && !isExistingMvdDay;

  let mvdDisabledReason: string | null = null;
  if (!hasActiveMvdTasks) {
    mvdDisabledReason = "No active MVD Tasks configured for this Domain.";
  } else if (weeklyMvdExhausted) {
    mvdDisabledReason = "Weekly MVD limit reached (0 / 2 remaining). Grade in Normal mode.";
  }

  const isMvdDisabled = effectiveReadOnly || mvdDisabledReason !== null || gradeMutation.isPending;

  const logErrorBanner = formatApiErrorBanner(
    logError,
    "Failed to save daily log. Changes were rolled back."
  );
  const gradeErrorBanner = formatApiErrorBanner(
    gradeError,
    "Failed to grade this Domain."
  );

  return (
    <article
      className={`space-y-4 rounded-xl border border-slate-200 bg-white p-4 shadow-xs dark:border-slate-800 dark:bg-slate-900 ${
        effectiveReadOnly ? "opacity-90" : ""
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-base font-semibold text-slate-900 dark:text-white">
              {domain.domain_name}
            </h3>
            <StatusBadge status={currentStatus} />
            {!domain.is_active ? (
              <>
                <Badge variant="archived">Archived</Badge>
                <Badge variant="inactive">Read-only</Badge>
              </>
            ) : null}
          </div>
          {domain.description ? (
            <p className="text-sm text-slate-600 dark:text-slate-400">{domain.description}</p>
          ) : null}
        </div>
        <Link
          to={`/domains/${domain.domain_id}`}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
          aria-label={`View ${domain.domain_name} analytics`}
        >
          <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Analytics</span>
        </Link>
      </div>

      {analytics ? (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-1 font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
            <Flame className="h-3.5 w-3.5 text-amber-500" aria-hidden="true" />
            Streak: {analytics.current_streak}
          </span>
          <span className="rounded-md bg-slate-100 px-2 py-1 font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
            Weekly Misses: {analytics.weekly_misses}
          </span>
          <span className="rounded-md bg-slate-100 px-2 py-1 font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
            Weekly MVDs: {analytics.weekly_mvd}
          </span>
          <span className="rounded-md bg-slate-100 px-2 py-1 font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
            MVD Left: {analytics.remaining_mvd_this_week} / 2
          </span>
        </div>
      ) : null}

      {analytics?.window_reset ? (
        <Banner tone="error" title="Window Reset Warning">
          Two or more losses recorded in the rolling 4-day window. Streak reset condition active.
        </Banner>
      ) : null}

      {analytics?.consecutive_mvd_warning ? (
        <Banner tone="warning" title="Consecutive MVD Warning">
          Two consecutive calendar-day MVDs recorded. A 3rd consecutive MVD will reset your streak.
        </Banner>
      ) : null}

      {savedMvdReason ? (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-900 dark:text-amber-200">
          <span className="font-semibold">MVD Reason:</span> {savedMvdReason}
        </div>
      ) : null}

      {logsChangedSinceGrade && domain.result !== null ? (
        <Banner tone="info">Logs changed since last grade — Re-grade to update.</Banner>
      ) : null}

      {logErrorBanner ? (
        <Banner tone="error" title={logErrorBanner.title}>
          {logErrorBanner.message}
        </Banner>
      ) : null}

      {gradeErrorBanner ? (
        <Banner tone="error" title={gradeErrorBanner.title}>
          {gradeErrorBanner.message}
        </Banner>
      ) : null}

      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-medium text-slate-600 dark:text-slate-300">
          <span>{progressText}</span>
          <span>Minimum: {domain.minimum}</span>
        </div>

        {domain.tasks.length === 0 ? (
          <p className="rounded-lg border border-dashed border-slate-200 px-3 py-2.5 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
            No tasks configured for this Domain yet.
          </p>
        ) : (
          <ul className="space-y-1.5">
            {domain.tasks.map((task) => {
              const isFeedbackOpen = openFeedbackTaskId === task.task_id;
              const taskDisabled = effectiveReadOnly || !task.is_active;

              return (
                <li
                  key={task.task_id}
                  className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-950/60"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2.5">
                      <input
                        type="checkbox"
                        id={`task-${domain.domain_id}-${task.task_id}`}
                        checked={task.completed === true}
                        disabled={taskDisabled}
                        onChange={() => handleToggleTask(task)}
                        className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500 dark:border-slate-600 dark:bg-slate-900"
                      />
                      <label
                        htmlFor={`task-${domain.domain_id}-${task.task_id}`}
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
                      {task.is_mvd ? <Badge variant="mvd">MVD</Badge> : null}
                      {!task.is_active ? <Badge variant="inactive">Inactive</Badge> : null}
                      {!taskDisabled ? (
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
                          onClick={() => handleOpenFeedback(task)}
                        >
                          <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                          <span className="sr-only sm:not-sr-only">Note</span>
                        </Button>
                      ) : null}
                    </div>
                  </div>

                  {!isFeedbackOpen && task.feedback ? (
                    <p className="pl-6 text-xs text-slate-600 dark:text-slate-400">
                      {task.feedback}
                    </p>
                  ) : null}

                  {isFeedbackOpen ? (
                    <form
                      onSubmit={(event) => handleSaveFeedback(event, task)}
                      className="space-y-2 pl-6 pt-1"
                    >
                      <label
                        htmlFor={`task-feedback-${domain.domain_id}-${task.task_id}`}
                        className="sr-only"
                      >
                        Task note
                      </label>
                      <input
                        id={`task-feedback-${domain.domain_id}-${task.task_id}`}
                        type="text"
                        maxLength={200}
                        value={feedbackDraft}
                        onChange={(event) => setFeedbackDraft(event.target.value)}
                        placeholder="Optional feedback (max 200 chars)..."
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                      />
                      <div className="flex items-center justify-end gap-2">
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => setOpenFeedbackTaskId(null)}
                        >
                          Cancel
                        </Button>
                        <Button
                          type="submit"
                          variant="secondary"
                          size="sm"
                          disabled={dailyLogMutation.isPending}
                        >
                          Save Note
                        </Button>
                      </div>
                    </form>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {!effectiveReadOnly ? (
        <div className="space-y-3 border-t border-slate-200 pt-3 dark:border-slate-800">
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="primary"
              size="sm"
              disabled={gradeMutation.isPending}
              onClick={handleNormalGrade}
            >
              {gradeMutation.isPending
                ? "Grading..."
                : domain.result
                  ? "Re-grade"
                  : "Grade"}
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={isMvdDisabled}
              aria-expanded={isMvdOpen}
              onClick={handleToggleMvdPanel}
            >
              <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
              Use MVD
            </Button>
          </div>

          {mvdDisabledReason ? (
            <p className="text-xs text-slate-500 dark:text-slate-400">{mvdDisabledReason}</p>
          ) : null}

          {isMvdOpen ? (
            <section
              aria-label="MVD Mode"
              className="space-y-3 rounded-lg border border-amber-500/35 bg-amber-500/5 p-3 dark:bg-amber-500/10"
            >
              {analytics?.consecutive_mvd_warning ? (
                <Banner tone="warning" title="Consecutive MVD Warning">
                  Using MVD today will count as a 3rd consecutive MVD and reset your streak.
                </Banner>
              ) : null}

              <form onSubmit={handleConfirmMvd} className="space-y-2.5">
                <div className="space-y-1">
                  <label
                    htmlFor={`mvd-reason-${domain.domain_id}`}
                    className="block text-xs font-medium text-slate-800 dark:text-slate-200"
                  >
                    MVD Reason
                  </label>
                  <textarea
                    id={`mvd-reason-${domain.domain_id}`}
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
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setIsMvdOpen(false);
                      setMvdValidationError(null);
                    }}
                  >
                    Cancel
                  </Button>
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    disabled={gradeMutation.isPending}
                  >
                    Confirm MVD
                  </Button>
                </div>
              </form>
            </section>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
