export interface DateRangeFilter {
  startDate?: string | null;
  endDate?: string | null;
}

export const queryKeys = {
  me: ["auth", "me"] as const,
  dashboard: (asOf: string) => ["dashboard", asOf] as const,
  days: (range?: DateRangeFilter) =>
    ["days", range?.startDate ?? null, range?.endDate ?? null] as const,
  day: (date: string) => ["day", date] as const,
  domains: (includeArchived = false) => ["domains", { includeArchived }] as const,
  domain: (domainId: number) => ["domain", domainId] as const,
  domainTasks: (domainId: number, includeArchived = false) =>
    ["domain", domainId, "tasks", { includeArchived }] as const,
  domainAnalytics: (domainId: number, asOf: string) =>
    ["domain", domainId, "analytics", asOf] as const,
  domainResults: (domainId: number, range?: DateRangeFilter) =>
    ["domain", domainId, "results", range?.startDate ?? null, range?.endDate ?? null] as const,
};
