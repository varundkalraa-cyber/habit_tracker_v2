import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, Check, Layers } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { formatApiErrorBanner } from "../api/errors";
import { queryKeys } from "../api/queryKeys";
import { fetchDashboard, fetchDay, upsertDayNotes } from "../api/tracking";
import type { DashboardDomainItem, DayDetailResponse, DayDomainView } from "../api/types";
import { DomainCheckInCard } from "../components/tracking/DomainCheckInCard";
import { Banner, Button, Card } from "../components/ui";
import { getLocalToday } from "../utils/date";

function buildDayDomainFallback(item: DashboardDomainItem): DayDomainView {
  return {
    domain_id: item.domain_id,
    domain_name: item.domain_name,
    description: item.description,
    is_primary: item.is_primary,
    minimum: item.minimum,
    is_active: true,
    result: item.today_status
      ? {
          domain_id: item.domain_id,
          user_id: 0,
          date: item.analytics.evaluation_cutoff,
          status: item.today_status,
          mvd_reason: item.today_mvd_reason,
        }
      : null,
    tasks: [],
  };
}

export function TodayPage() {
  const today = getLocalToday();
  const queryClient = useQueryClient();

  const [notesDraft, setNotesDraft] = useState("");
  const [notesSyncedForDate, setNotesSyncedForDate] = useState<string | null>(null);
  const [notesSavedNotice, setNotesSavedNotice] = useState(false);

  const dashboardQuery = useQuery({
    queryKey: queryKeys.dashboard(today),
    queryFn: () => fetchDashboard(today),
  });

  const dayQuery = useQuery({
    queryKey: queryKeys.day(today),
    queryFn: () => fetchDay(today),
  });

  useEffect(() => {
    if (dayQuery.data && notesSyncedForDate !== dayQuery.data.date) {
      setNotesDraft(dayQuery.data.notes ?? "");
      setNotesSyncedForDate(dayQuery.data.date);
    }
  }, [dayQuery.data, notesSyncedForDate]);

  const notesMutation = useMutation({
    mutationFn: (notes: string | null) => upsertDayNotes(today, { notes }),
    onSuccess: (saved) => {
      queryClient.setQueryData<DayDetailResponse>(queryKeys.day(today), (prev) =>
        prev ? { ...prev, notes: saved.notes } : prev
      );
      setNotesDraft(saved.notes ?? "");
      setNotesSavedNotice(true);
    },
  });

  const handleSaveNotes = (event: FormEvent) => {
    event.preventDefault();
    setNotesSavedNotice(false);
    const trimmed = notesDraft.trim();
    notesMutation.mutate(trimmed.length > 0 ? trimmed : null);
  };

  const dayDomainById = new Map<number, DayDomainView>(
    (dayQuery.data?.domains ?? []).map((domain) => [domain.domain_id, domain])
  );

  const primaryDomains = dashboardQuery.data?.primary_domains ?? [];
  const secondaryDomains = dashboardQuery.data?.secondary_domains ?? [];
  const hasActiveDomains = primaryDomains.length > 0 || secondaryDomains.length > 0;

  const isLoading = dashboardQuery.isLoading || dayQuery.isLoading;
  const loadError = formatApiErrorBanner(
    dashboardQuery.error ?? dayQuery.error,
    "Failed to load today's dashboard and check-in data."
  );
  const notesError = formatApiErrorBanner(
    notesMutation.error,
    "Failed to save day notes."
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Today
          </h1>
          <p className="mt-1 inline-flex items-center gap-1.5 text-sm text-slate-600 dark:text-slate-400">
            <Calendar className="h-4 w-4" aria-hidden="true" />
            <span>{today}</span>
          </p>
        </div>
      </div>

      {loadError ? (
        <Banner tone="error" title={loadError.title}>
          {loadError.message}
        </Banner>
      ) : null}

      <Card className="space-y-3">
        <form onSubmit={handleSaveNotes} className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <label
              htmlFor="today-day-notes"
              className="text-sm font-medium text-slate-800 dark:text-slate-200"
            >
              Day Notes
            </label>
            {notesSavedNotice ? (
              <span
                role="status"
                className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 dark:text-emerald-300"
              >
                <Check className="h-3.5 w-3.5" aria-hidden="true" />
                Notes saved
              </span>
            ) : null}
          </div>
          <textarea
            id="today-day-notes"
            rows={2}
            value={notesDraft}
            onChange={(event) => {
              setNotesDraft(event.target.value);
              if (notesSavedNotice) setNotesSavedNotice(false);
            }}
            placeholder="Capture day-level context, energy level, or blockers..."
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 dark:placeholder:text-slate-500"
          />
          {notesError ? (
            <Banner tone="error" title={notesError.title}>
              {notesError.message}
            </Banner>
          ) : null}
          <div className="flex justify-end">
            <Button
              type="submit"
              variant="secondary"
              size="sm"
              disabled={notesMutation.isPending}
            >
              {notesMutation.isPending ? "Saving..." : "Save Notes"}
            </Button>
          </div>
        </form>
      </Card>

      {isLoading ? (
        <Card>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Loading today&apos;s Domains...
          </p>
        </Card>
      ) : !hasActiveDomains && !loadError ? (
        <Card className="space-y-3 text-center py-8">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400">
            <Layers className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">
            No active Domains yet
          </h2>
          <p className="mx-auto max-w-md text-sm text-slate-600 dark:text-slate-400">
            Create your first Primary or Secondary Domain and add Tasks to start tracking daily
            progress.
          </p>
          <div className="pt-1">
            <Link
              to="/domains"
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 px-3.5 py-2 text-sm font-medium text-white transition-colors hover:bg-emerald-500"
            >
              Manage Domains
            </Link>
          </div>
        </Card>
      ) : (
        <div className="space-y-6">
          {primaryDomains.length > 0 ? (
            <section aria-labelledby="today-primary-domains-heading" className="space-y-3">
              <h2
                id="today-primary-domains-heading"
                className="text-xs font-semibold tracking-wider text-slate-500 uppercase dark:text-slate-400"
              >
                Primary Domains ({primaryDomains.length})
              </h2>
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {primaryDomains.map((item) => {
                  const dayDomain =
                    dayDomainById.get(item.domain_id) ?? buildDayDomainFallback(item);
                  return (
                    <DomainCheckInCard
                      key={item.domain_id}
                      date={today}
                      domain={dayDomain}
                      analytics={item.analytics}
                    />
                  );
                })}
              </div>
            </section>
          ) : null}

          {secondaryDomains.length > 0 ? (
            <section aria-labelledby="today-secondary-domains-heading" className="space-y-3">
              <h2
                id="today-secondary-domains-heading"
                className="text-xs font-semibold tracking-wider text-slate-500 uppercase dark:text-slate-400"
              >
                Secondary Domains ({secondaryDomains.length})
              </h2>
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {secondaryDomains.map((item) => {
                  const dayDomain =
                    dayDomainById.get(item.domain_id) ?? buildDayDomainFallback(item);
                  return (
                    <DomainCheckInCard
                      key={item.domain_id}
                      date={today}
                      domain={dayDomain}
                      analytics={item.analytics}
                    />
                  );
                })}
              </div>
            </section>
          ) : null}
        </div>
      )}
    </div>
  );
}
