import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { formatApiErrorBanner } from "../../api/errors";
import { queryKeys } from "../../api/queryKeys";
import { upsertDayNotes } from "../../api/tracking";
import type { DayDetailResponse } from "../../api/types";
import { Banner, Button, Card } from "../ui";

export interface DayNotesCardProps {
  date: string;
  initialNotes?: string | null;
  isLoaded: boolean;
  inputId?: string;
}

export function DayNotesCard({
  date,
  initialNotes = null,
  isLoaded,
  inputId = `day-notes-${date}`,
}: DayNotesCardProps) {
  const queryClient = useQueryClient();

  const [notesDraft, setNotesDraft] = useState(() => (isLoaded ? (initialNotes ?? "") : ""));
  const [hasSyncedInitial, setHasSyncedInitial] = useState(isLoaded);
  const [notesSavedNotice, setNotesSavedNotice] = useState(false);

  useEffect(() => {
    if (isLoaded && !hasSyncedInitial) {
      setNotesDraft(initialNotes ?? "");
      setHasSyncedInitial(true);
    }
  }, [isLoaded, hasSyncedInitial, initialNotes]);

  const notesMutation = useMutation({
    mutationFn: (notes: string | null) => upsertDayNotes(date, { notes }),
    onSuccess: (saved) => {
      queryClient.setQueryData<DayDetailResponse>(queryKeys.day(date), (prev) =>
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

  const notesError = formatApiErrorBanner(
    notesMutation.error,
    "Failed to save day notes."
  );

  return (
    <Card className="space-y-3">
      <form onSubmit={handleSaveNotes} className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <label
            htmlFor={inputId}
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
          id={inputId}
          rows={2}
          value={notesDraft}
          onChange={(event) => {
            setNotesDraft(event.target.value);
            setHasSyncedInitial(true);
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
  );
}
