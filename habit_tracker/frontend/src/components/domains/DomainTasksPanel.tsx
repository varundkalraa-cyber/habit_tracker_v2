import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { ApiError } from "../../api/client";
import { queryKeys } from "../../api/queryKeys";
import { createTask, deactivateTask, fetchDomainTasks, updateTask } from "../../api/tasks";
import type { DomainResponse, TaskCreate, TaskResponse, TaskUpdate } from "../../api/types";
import { getLocalToday } from "../../utils/date";
import { Badge, Banner, Button } from "../ui";
import { TaskFormModal } from "./TaskFormModal";

export interface DomainTasksPanelProps {
  domain: DomainResponse;
}

export function DomainTasksPanel({ domain }: DomainTasksPanelProps) {
  const queryClient = useQueryClient();
  const isArchived = !domain.is_active;
  const [includeInactive, setIncludeInactive] = useState(false);
  const [panelError, setPanelError] = useState<string | null>(null);
  const [modalState, setModalState] = useState<
    { open: false } | { open: true; mode: "create" } | { open: true; mode: "edit"; task: TaskResponse }
  >({ open: false });

  const tasksQuery = useQuery({
    queryKey: queryKeys.domainTasks(domain.domain_id, includeInactive),
    queryFn: () => fetchDomainTasks(domain.domain_id, includeInactive),
  });

  const invalidateTaskDependents = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["domain", domain.domain_id, "tasks"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      queryClient.invalidateQueries({ queryKey: ["day"] }),
    ]);
  };

  const createMutation = useMutation({
    mutationFn: (payload: TaskCreate) => createTask(domain.domain_id, payload),
    onSuccess: async () => {
      setPanelError(null);
      await invalidateTaskDependents();
      setModalState({ open: false });
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ taskId, payload }: { taskId: number; payload: TaskUpdate }) =>
      updateTask(taskId, payload),
    onSuccess: async () => {
      setPanelError(null);
      await invalidateTaskDependents();
      setModalState({ open: false });
    },
  });

  const deactivateMutation = useMutation({
    mutationFn: (taskId: number) => deactivateTask(taskId),
    onSuccess: async () => {
      setPanelError(null);
      await invalidateTaskDependents();
    },
    onError: (error) => {
      setPanelError(
        error instanceof ApiError ? error.message : "Unable to deactivate Task. Please try again."
      );
    },
  });

  const openCreateModal = () => {
    setPanelError(null);
    createMutation.reset();
    updateMutation.reset();
    setModalState({ open: true, mode: "create" });
  };

  const openEditModal = (task: TaskResponse) => {
    setPanelError(null);
    createMutation.reset();
    updateMutation.reset();
    setModalState({ open: true, mode: "edit", task });
  };

  const closeModal = () => {
    setModalState({ open: false });
  };

  const tasks = tasksQuery.data ?? [];
  const today = getLocalToday();

  return (
    <div className="mt-4 border-t border-slate-200 pt-4 dark:border-slate-800">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="text-xs font-semibold tracking-wider text-slate-500 uppercase dark:text-slate-400">
            Tasks
          </h3>
          <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(event) => setIncludeInactive(event.target.checked)}
              className="h-3.5 w-3.5 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
            />
            Include inactive &amp; past
          </label>
        </div>

        <Button size="sm" variant="secondary" disabled={isArchived} onClick={openCreateModal}>
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          Add Task
        </Button>
      </div>

      {panelError ? (
        <Banner tone="error" title="Task action failed" className="mb-3">
          {panelError}
        </Banner>
      ) : null}

      {tasksQuery.isError ? (
        <Banner tone="error" title="Failed to load Tasks" className="mb-3">
          {tasksQuery.error instanceof ApiError
            ? tasksQuery.error.message
            : "Unable to load Tasks for this Domain."}
        </Banner>
      ) : null}

      {tasksQuery.isPending ? (
        <p className="text-xs text-slate-500 dark:text-slate-400">Loading Tasks...</p>
      ) : tasks.length === 0 ? (
        <p className="text-xs text-slate-500 dark:text-slate-400">
          No Tasks found for this Domain.
        </p>
      ) : (
        <ul className="space-y-2">
          {tasks.map((task) => {
            const effectiveDate = task.active_from ?? task.created_at.slice(0, 10);
            const isPastOneOff = task.is_recurring === false && effectiveDate < today;
            return (
              <li
                key={task.task_id}
                className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-950/60 ${
                  !task.is_active || isPastOneOff ? "opacity-75" : ""
                }`}
              >
                <div className="flex min-w-0 flex-wrap items-center gap-2">
                  <span className="text-sm text-slate-900 dark:text-slate-100">
                    {task.description}
                  </span>
                  {task.is_recurring === false ? <Badge variant="neutral">One-off</Badge> : null}
                  {task.is_mvd ? <Badge variant="mvd">MVD</Badge> : null}
                  {!task.is_active ? <Badge variant="inactive">Inactive</Badge> : null}
                  {isPastOneOff ? (
                    <Badge variant="inactive">Past ({effectiveDate})</Badge>
                  ) : null}
                </div>

                <div className="flex items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={isArchived || deactivateMutation.isPending}
                    onClick={() => openEditModal(task)}
                  >
                    <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                    Edit
                  </Button>
                  {task.is_active && task.is_recurring !== false ? (
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={isArchived || deactivateMutation.isPending}
                      onClick={() => deactivateMutation.mutate(task.task_id)}
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Deactivate
                    </Button>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <TaskFormModal
        open={modalState.open}
        mode={modalState.open ? modalState.mode : "create"}
        initialTask={modalState.open && modalState.mode === "edit" ? modalState.task : null}
        isSubmitting={createMutation.isPending || updateMutation.isPending}
        error={
          modalState.open && modalState.mode === "edit"
            ? updateMutation.error
            : createMutation.error
        }
        onClose={closeModal}
        onSubmitCreate={async (payload) => {
          try {
            await createMutation.mutateAsync(payload);
          } catch {
            // Error is surfaced by createMutation.error
          }
        }}
        onSubmitEdit={async (taskId, payload) => {
          try {
            await updateMutation.mutateAsync({ taskId, payload });
          } catch {
            // Error is surfaced by updateMutation.error
          }
        }}
      />
    </div>
  );
}
