import { apiRequest } from "./client";
import type { TaskCreate, TaskResponse, TaskUpdate } from "./types";

export function fetchDomainTasks(
  domainId: number,
  includeArchived = false
): Promise<TaskResponse[]> {
  return apiRequest<TaskResponse[]>(`/domains/${domainId}/tasks`, {
    method: "GET",
    query: includeArchived ? { include_archived: true } : undefined,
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
