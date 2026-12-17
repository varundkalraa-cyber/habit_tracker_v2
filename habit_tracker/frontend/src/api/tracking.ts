import { apiRequest } from "./client";
import type {
  DailyLogResponse,
  DailyLogUpsert,
  DashboardResponse,
  DayDetailResponse,
  DayNotesUpsert,
  DayResponse,
  DomainGradeRequest,
  DomainResultResponse,
} from "./types";

export function fetchDashboard(asOf: string): Promise<DashboardResponse> {
  return apiRequest<DashboardResponse>("/dashboard", {
    method: "GET",
    query: { as_of: asOf },
  });
}

export function fetchDay(date: string): Promise<DayDetailResponse> {
  return apiRequest<DayDetailResponse>(`/days/${date}`, {
    method: "GET",
  });
}

export function upsertDayNotes(date: string, payload: DayNotesUpsert): Promise<DayResponse> {
  return apiRequest<DayResponse>(`/days/${date}`, {
    method: "PUT",
    body: payload,
  });
}

export function upsertDailyLog(
  taskId: number,
  date: string,
  payload: DailyLogUpsert
): Promise<DailyLogResponse> {
  return apiRequest<DailyLogResponse>(`/tasks/${taskId}/logs/${date}`, {
    method: "PUT",
    body: payload,
  });
}

export function gradeDomainDay(
  date: string,
  domainId: number,
  payload: DomainGradeRequest
): Promise<DomainResultResponse> {
  return apiRequest<DomainResultResponse>(`/days/${date}/domains/${domainId}/result`, {
    method: "PUT",
    body: payload,
  });
}
