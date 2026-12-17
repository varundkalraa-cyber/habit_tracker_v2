import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Flame } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { fetchDomain, fetchDomainAnalytics, fetchDomainResults } from "../api/domains";
import { formatApiErrorBanner } from "../api/errors";
import { type DateRangeFilter, queryKeys } from "../api/queryKeys";
import { Badge, Banner, Button, Card, StatusBadge } from "../components/ui";
import { getLocalToday } from "../utils/date";

function isDomainNotFoundError(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 404 || error.code === "DOMAIN_NOT_FOUND");
}

export function DomainDetailPage() {
  const { id } = useParams<{ id: string }>();
  const parsedId = id && /^\d+$/.test(id) ? Number(id) : null;
  const isValidId = parsedId !== null && parsedId > 0;
  const domainId = isValidId ? parsedId : 0;
  const today = getLocalToday();

  const [startDateDraft, setStartDateDraft] = useState("");
  const [endDateDraft, setEndDateDraft] = useState("");
  const [appliedRange, setAppliedRange] = useState<DateRangeFilter>({});

  const domainQuery = useQuery({
    queryKey: queryKeys.domain(domainId),
    queryFn: () => fetchDomain(domainId),
    enabled: isValidId,
  });

  const analyticsQuery = useQuery({
    queryKey: queryKeys.domainAnalytics(domainId, today),
    queryFn: () => fetchDomainAnalytics(domainId, today),
    enabled: isValidId,
  });

  const resultsQuery = useQuery({
    queryKey: queryKeys.domainResults(domainId, appliedRange),
    queryFn: () => fetchDomainResults(domainId, appliedRange),
    enabled: isValidId,
  });

  const notFoundError =
    !isValidId ||
    isDomainNotFoundError(domainQuery.error) ||
    isDomainNotFoundError(analyticsQuery.error);

  if (notFoundError) {
    const detailMessage =
      domainQuery.error instanceof ApiError
        ? domainQuery.error.message
        : analyticsQuery.error instanceof ApiError
          ? analyticsQuery.error.message
          : "Domain not found.";

    return (
      <div className="space-y-4">
        <Link
          to="/domains"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to Domains</span>
        </Link>
        <Card className="space-y-3 py-8 text-center">
          <h1 className="text-xl font-semibold text-slate-900 dark:text-white">
            Domain not found
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">{detailMessage}</p>
        </Card>
      </div>
    );
  }

  const handleApplyFilter = (event: FormEvent) => {
    event.preventDefault();
    setAppliedRange({
      startDate: startDateDraft || null,
      endDate: endDateDraft || null,
    });
  };

  const handleClearFilter = () => {
    setStartDateDraft("");
    setEndDateDraft("");
    setAppliedRange({});
  };

  const headerError = formatApiErrorBanner(
    domainQuery.error ?? analyticsQuery.error,
    "Failed to load Domain analytics."
  );
  const resultsError = formatApiErrorBanner(
    resultsQuery.error,
    "Failed to load Domain result history."
  );

  const domain = domainQuery.data;
  const analytics = analyticsQuery.data;
  const results = resultsQuery.data ?? [];
  const isLoadingHeader = domainQuery.isLoading || analyticsQuery.isLoading;
  const hasFilterValues =
    Boolean(startDateDraft) ||
    Boolean(endDateDraft) ||
    Boolean(appliedRange.startDate) ||
    Boolean(appliedRange.endDate);

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <Link
          to="/domains"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to Domains</span>
        </Link>

        {domain ? (
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
                {domain.domain_name}
              </h1>
              <Badge variant={domain.is_primary ? "primary" : "neutral"}>
                {domain.is_primary ? "Primary" : "Secondary"}
              </Badge>
              {!domain.is_active ? <Badge variant="archived">Archived</Badge> : null}
            </div>
            {domain.description ? (
              <p className="text-sm text-slate-600 dark:text-slate-400">{domain.description}</p>
            ) : null}
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Daily Minimum: {domain.minimum} {domain.minimum === 1 ? "task" : "tasks"}
            </p>
          </div>
        ) : (
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Domain Analytics
          </h1>
        )}
      </div>

      {headerError ? (
        <Banner tone="error" title={headerError.title}>
          {headerError.message}
        </Banner>
      ) : null}

      {isLoadingHeader ? (
        <Card>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Loading Domain analytics...
          </p>
        </Card>
      ) : analytics ? (
        <div className="space-y-4">
          {analytics.window_reset ? (
            <Banner tone="error" title="Window Reset Warning">
              Two or more losses recorded in the rolling 4-day window. Streak reset condition
              active.
            </Banner>
          ) : null}

          {analytics.consecutive_mvd_warning ? (
            <Banner tone="warning" title="Consecutive MVD Warning">
              Two consecutive calendar-day MVDs recorded. A 3rd consecutive MVD will reset your
              streak.
            </Banner>
          ) : null}

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Card className="space-y-1">
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Current Streak
              </p>
              <p className="inline-flex items-center gap-1.5 text-xl font-semibold text-slate-900 dark:text-white">
                <Flame className="h-5 w-5 text-amber-500" aria-hidden="true" />
                <span>{analytics.current_streak}</span>
              </p>
            </Card>

            <Card className="space-y-1">
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Total Misses
              </p>
              <p className="text-xl font-semibold text-slate-900 dark:text-white">
                {analytics.misses}
              </p>
            </Card>

            <Card className="space-y-1">
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Weekly Misses
              </p>
              <p className="text-xl font-semibold text-slate-900 dark:text-white">
                {analytics.weekly_misses}
              </p>
            </Card>

            <Card className="space-y-1">
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Weekly MVDs
              </p>
              <p className="text-xl font-semibold text-slate-900 dark:text-white">
                {analytics.weekly_mvd}
              </p>
            </Card>

            <Card className="space-y-1">
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Remaining MVDs
              </p>
              <p className="text-xl font-semibold text-slate-900 dark:text-white">
                {analytics.remaining_mvd_this_week} / 2
              </p>
            </Card>

            <Card className="space-y-1">
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Evaluation Cutoff
              </p>
              <p className="text-base font-semibold text-slate-900 dark:text-white">
                {analytics.evaluation_cutoff}
              </p>
            </Card>

            <Card className="space-y-1">
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Graded Today
              </p>
              <p className="text-base font-semibold text-slate-900 dark:text-white">
                {analytics.graded_today ? "Yes" : "No"}
              </p>
            </Card>
          </div>
        </div>
      ) : null}

      <Card className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              Domain Result History
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Chronological daily outcomes (oldest to newest).
            </p>
          </div>

          <form onSubmit={handleApplyFilter} className="flex flex-wrap items-end gap-2">
            <div className="space-y-1">
              <label
                htmlFor="results-start-date"
                className="block text-xs font-medium text-slate-600 dark:text-slate-300"
              >
                Start date
              </label>
              <input
                id="results-start-date"
                type="date"
                value={startDateDraft}
                onChange={(event) => setStartDateDraft(event.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <div className="space-y-1">
              <label
                htmlFor="results-end-date"
                className="block text-xs font-medium text-slate-600 dark:text-slate-300"
              >
                End date
              </label>
              <input
                id="results-end-date"
                type="date"
                value={endDateDraft}
                onChange={(event) => setEndDateDraft(event.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <Button type="submit" variant="primary" size="sm">
              Apply Filter
            </Button>
            {hasFilterValues ? (
              <Button type="button" variant="ghost" size="sm" onClick={handleClearFilter}>
                Clear
              </Button>
            ) : null}
          </form>
        </div>

        {resultsError ? (
          <Banner tone="error" title={resultsError.title}>
            {resultsError.message}
          </Banner>
        ) : null}

        {resultsQuery.isLoading ? (
          <p className="text-sm text-slate-500 dark:text-slate-400">Loading result history...</p>
        ) : !resultsError && results.length === 0 ? (
          <p className="rounded-lg border border-dashed border-slate-200 px-4 py-6 text-center text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400">
            No Domain Results recorded for this date range.
          </p>
        ) : !resultsError ? (
          <div className="overflow-x-auto">
            <table
              aria-label="Domain Result History"
              className="w-full border-collapse text-left text-sm"
            >
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold tracking-wider text-slate-500 uppercase dark:border-slate-800 dark:text-slate-400">
                  <th className="py-2 pr-4">Date</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2">MVD Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {results.map((result) => (
                  <tr key={result.date}>
                    <td className="py-2.5 pr-4 whitespace-nowrap font-medium">
                      <Link
                        to={`/history/${result.date}`}
                        className="text-emerald-700 hover:underline dark:text-emerald-400"
                      >
                        {result.date}
                      </Link>
                    </td>
                    <td className="py-2.5 pr-4 whitespace-nowrap">
                      <StatusBadge status={result.status} />
                    </td>
                    <td className="py-2.5 text-slate-600 dark:text-slate-300">
                      {result.mvd_reason ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </Card>
    </div>
  );
}
