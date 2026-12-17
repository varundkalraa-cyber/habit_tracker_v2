import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Flame, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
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
import { MvdGradingPanel } from "./MvdGradingPanel";
import { TaskCheckInRow } from "./TaskCheckInRow";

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
  const [isMvdOpen, setIsMvdOpen] = useState(false);

  useEffect(() => {
    setLogError(null);
    setGradeError(null);
    setLogsChangedSinceGrade(false);
    setOpenFeedbackTaskId(null);
    setIsMvdOpen(false);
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
      setGradeError(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
        queryClient.invalidateQueries({ queryKey: queryKeys.day(date) }),
        queryClient.invalidateQueries({ queryKey: queryKeys.domain(domain.domain_id) }),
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

  const handleToggleFeedback = (task: DayTaskView) => {
    setOpenFeedbackTaskId((current) => (current === task.task_id ? null : task.task_id));
  };

  const handleSaveFeedback = (task: DayTaskView, feedback: string | null) => {
    dailyLogMutation.mutate(
      {
        taskId: task.task_id,
        completed: Boolean(task.completed),
        feedback,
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
      return;
    }
    setGradeError(null);
    setIsMvdOpen(true);
  };

  const handleConfirmMvd = (mvdReason: string) => {
    gradeMutation.mutate({
      mvd_status: true,
      mvd_reason: mvdReason,
    });
  };

  const activeTasks = domain.tasks.filter((task) => task.is_active);
  const activeMvdTasks = activeTasks.filter((task) => task.is_mvd);
  const completedActiveCount = activeTasks.filter((task) => task.completed === true).length;
  const completedRecordedCount = domain.tasks.filter((task) => task.completed === true).length;
  const remainingForWin = Math.max(0, domain.minimum - completedActiveCount);

  const progressText = effectiveReadOnly
    ? domain.tasks.length > 0
      ? `${completedRecordedCount} / ${domain.tasks.length} recorded tasks completed`
      : "No recorded tasks"
    : remainingForWin > 0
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
      <div className="min-w-0 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">
            <Link
              to={`/domains/${domain.domain_id}`}
              className="hover:text-emerald-600 hover:underline dark:hover:text-emerald-400"
            >
              {domain.domain_name}
            </Link>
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
            {domain.tasks.map((task) => (
              <TaskCheckInRow
                key={task.task_id}
                domainId={domain.domain_id}
                task={task}
                disabled={effectiveReadOnly || !task.is_active}
                isFeedbackOpen={openFeedbackTaskId === task.task_id}
                isSaving={dailyLogMutation.isPending}
                onToggle={handleToggleTask}
                onToggleFeedback={handleToggleFeedback}
                onSaveFeedback={handleSaveFeedback}
                onCancelFeedback={() => setOpenFeedbackTaskId(null)}
              />
            ))}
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
            <MvdGradingPanel
              domainId={domain.domain_id}
              initialReason={domain.result?.mvd_reason ?? ""}
              consecutiveMvdWarning={Boolean(analytics?.consecutive_mvd_warning)}
              isPending={gradeMutation.isPending}
              onConfirm={handleConfirmMvd}
              onCancel={() => setIsMvdOpen(false)}
            />
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
