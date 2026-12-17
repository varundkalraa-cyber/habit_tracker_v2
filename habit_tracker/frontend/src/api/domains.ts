import { apiRequest } from "./client";
import type { DateRangeFilter } from "./queryKeys";
import type {
  DomainAnalyticsResponse,
  DomainCreate,
  DomainResponse,
  DomainResultResponse,
  DomainUpdate,
} from "./types";

export function fetchDomains(includeArchived = false): Promise<DomainResponse[]> {
  return apiRequest<DomainResponse[]>("/domains", {
    method: "GET",
    query: includeArchived ? { include_archived: true } : undefined,
  });
}

export function fetchDomain(domainId: number): Promise<DomainResponse> {
  return apiRequest<DomainResponse>(`/domains/${domainId}`, {
    method: "GET",
  });
}

export function fetchDomainAnalytics(
  domainId: number,
  asOf: string
): Promise<DomainAnalyticsResponse> {
  return apiRequest<DomainAnalyticsResponse>(`/domains/${domainId}/analytics`, {
    method: "GET",
    query: { as_of: asOf },
  });
}

export function fetchDomainResults(
  domainId: number,
  range?: DateRangeFilter
): Promise<DomainResultResponse[]> {
  return apiRequest<DomainResultResponse[]>(`/domains/${domainId}/results`, {
    method: "GET",
    query: {
      start_date: range?.startDate || undefined,
      end_date: range?.endDate || undefined,
    },
  });
}

export function createDomain(payload: DomainCreate): Promise<DomainResponse> {
  return apiRequest<DomainResponse>("/domains", {
    method: "POST",
    body: payload,
  });
}

export function updateDomain(domainId: number, payload: DomainUpdate): Promise<DomainResponse> {
  return apiRequest<DomainResponse>(`/domains/${domainId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function archiveDomain(domainId: number): Promise<DomainResponse> {
  return apiRequest<DomainResponse>(`/domains/${domainId}`, {
    method: "DELETE",
  });
}

export function reactivateDomain(domainId: number): Promise<DomainResponse> {
  return apiRequest<DomainResponse>(`/domains/${domainId}/reactivate`, {
    method: "POST",
  });
}
