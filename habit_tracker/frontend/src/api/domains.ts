import { apiRequest } from "./client";
import type { DomainCreate, DomainResponse, DomainUpdate } from "./types";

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
