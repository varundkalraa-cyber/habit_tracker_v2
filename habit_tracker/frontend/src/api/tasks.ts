import { apiRequest } from "./client";
import type { TaskCreate, TaskResponse, TaskUpdate } from "./types";

export function fetchDomainTasks(
  domainId: number,
  includeArchived = false,
  asOf?: string
): Promise<TaskResponse[]> {
  const query: Record<string, string | boolean> = {};
  if (includeArchived) {
    query.include_archived = true;
  }
  if (asOf) {
    query.as_of = asOf;
  }
  return apiRequest<TaskResponse[]>(`/domains/${domainId}/tasks`, {
    method: "GET",
    query: Object.keys(query).length > 0 ? query : undefined,
  });
}

export function createTask(domainId: number, payload: TaskCreate): Promise<TaskResponse> {
  return apiRequest<TaskResponse>(`/domains/${domainId}/tasks`, {
    method: "POST",
    body: payload,
  });
}

export function updateTask(taskId: number, payload: TaskUpdate): Promise<TaskResponse> {
  return apiRequest<TaskResponse>(`/tasks/${taskId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function deactivateTask(taskId: number): Promise<TaskResponse> {
  return apiRequest<TaskResponse>(`/tasks/${taskId}`, {
    method: "DELETE",
  });
}
