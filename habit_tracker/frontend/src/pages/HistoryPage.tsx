import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, Check, ChevronLeft, ChevronRight, Layers } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { formatApiErrorBanner } from "../api/errors";
import { queryKeys } from "../api/queryKeys";
import { fetchDay, upsertDayNotes } from "../api/tracking";
import type { DayDetailResponse } from "../api/types";
import { DomainCheckInCard } from "../components/tracking/DomainCheckInCard";
import { Banner, Button, Card } from "../components/ui";
import { getLocalToday, isValidIsoDate, shiftLocalDate } from "../utils/date";

export function HistoryPage() {
  const { date: dateParam } = useParams<{ date?: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const today = getLocalToday();

  const needsRedirect =
    dateParam !== undefined && (!isValidIsoDate(dateParam) || dateParam > today);
  const selectedDate = !dateParam || needsRedirect ? today : dateParam;
  const isAtToday = selectedDate >= today;

  const [notesDraft, setNotesDraft] = useState("");
  const [notesSyncedForDate, setNotesSyncedForDate] = useState<string | null>(null);
  const [notesSavedNotice, setNotesSavedNotice] = useState(false);

  const dayQuery = useQuery({
    queryKey: queryKeys.day(selectedDate),
    queryFn: () => fetchDay(selectedDate),
    enabled: !needsRedirect,
  });

  const notesMutation = useMutation({
    mutationFn: (notes: string | null) => upsertDayNotes(selectedDate, { notes }),
    onSuccess: (saved) => {
      queryClient.setQueryData<DayDetailResponse>(queryKeys.day(selectedDate), (prev) =>
        prev ? { ...prev, notes: saved.notes } : prev
      );
      setNotesDraft(saved.notes ?? "");
      setNotesSavedNotice(true);
    },
  });

  useEffect(() => {
    setNotesSavedNotice(false);
    notesMutation.reset();
    if (dayQuery.data?.date === selectedDate) {
      setNotesDraft(dayQuery.data.notes ?? "");
      setNotesSyncedForDate(selectedDate);
    } else {
      setNotesDraft("");
      setNotesSyncedForDate(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedDate]);

  useEffect(() => {
    if (dayQuery.data && dayQuery.data.date === selectedDate && notesSyncedForDate !== selectedDate) {
      setNotesDraft(dayQuery.data.notes ?? "");
      setNotesSyncedForDate(selectedDate);
    }
  }, [dayQuery.data, selectedDate, notesSyncedForDate]);

  if (needsRedirect) {
    return <Navigate to={`/history/${today}`} replace />;
  }

  const navigateToDate = (targetDate: string) => {
    if (!isValidIsoDate(targetDate)) return;
    const cappedDate = targetDate > today ? today : targetDate;
    navigate(`/history/${cappedDate}`);
  };

  const handlePreviousDay = () => {
    navigateToDate(shiftLocalDate(selectedDate, -1));
  };

  const handleNextDay = () => {
    if (isAtToday) return;
    navigateToDate(shiftLocalDate(selectedDate, 1));
  };

  const handleSaveNotes = (event: FormEvent) => {
    event.preventDefault();
    setNotesSavedNotice(false);
    const trimmed = notesDraft.trim();
    notesMutation.mutate(trimmed.length > 0 ? trimmed : null);
  };

  const loadError = formatApiErrorBanner(
    dayQuery.error,
    "Failed to load historical day data."
  );
  const notesError = formatApiErrorBanner(
    notesMutation.error,
    "Failed to save day notes."
  );

  const domains = dayQuery.data?.domains ?? [];
  const activePrimary = domains.filter((domain) => domain.is_active && domain.is_primary);
  const activeSecondary = domains.filter((domain) => domain.is_active && !domain.is_primary);
  const archivedDomains = domains.filter((domain) => !domain.is_active);

  const domainSections = [
    {
      id: "history-primary-domains-heading",
      label: "Primary Domains",
      items: activePrimary,
    },
    {
      id: "history-secondary-domains-heading",
      label: "Secondary Domains",
      items: activeSecondary,
    },
    {
      id: "history-archived-domains-heading",
      label: "Archived Domains (Read-only)",
      items: archivedDomains,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            History
          </h1>
          <p className="mt-1 inline-flex items-center gap-1.5 text-sm text-slate-600 dark:text-slate-400">
            <Calendar className="h-4 w-4" aria-hidden="true" />
            <span>{selectedDate}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={handlePreviousDay}
            aria-label="Previous day"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            <span>Prev</span>
          </Button>

          <label htmlFor="history-date-picker" className="sr-only">
            Select date
          </label>
          <input
            id="history-date-picker"
            type="date"
            max={today}
            value={selectedDate}
            onChange={(event) => navigateToDate(event.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          />

          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={isAtToday}
            onClick={handleNextDay}
            aria-label="Next day"
          >
            <span>Next</span>
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </Button>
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
              htmlFor="history-day-notes"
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
            id="history-day-notes"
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

      {dayQuery.isLoading ? (
        <Card>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Loading historical Day...
          </p>
        </Card>
      ) : !dayQuery.isError && domains.length === 0 ? (
        <Card className="space-y-3 py-8 text-center">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400">
            <Layers className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">
            No Domains recorded for {selectedDate}
          </h2>
          <p className="mx-auto max-w-md text-sm text-slate-600 dark:text-slate-400">
            Create an active Domain to start logging habits or select another date.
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
      ) : !dayQuery.isError && dayQuery.data ? (
        <div className="space-y-6">
          {domainSections.map(({ id, label, items }) =>
            items.length > 0 ? (
              <section key={id} aria-labelledby={id} className="space-y-3">
                <h2
                  id={id}
                  className="text-xs font-semibold tracking-wider text-slate-500 uppercase dark:text-slate-400"
                >
                  {label} ({items.length})
                </h2>
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  {items.map((domain) => (
                    <DomainCheckInCard
                      key={domain.domain_id}
                      date={selectedDate}
                      domain={domain}
                      analytics={null}
                    />
                  ))}
                </div>
              </section>
            ) : null
          )}
        </div>
      ) : null}
    </div>
  );
}
