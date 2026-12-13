from datetime import date, datetime, timedelta

VALID_STATUSES = ("WIN", "LOSS", "MVD")


def _expand_calendar_history(hist: list[dict]) -> list[tuple[date, str]]:
    if not hist:
        return []

    by_date: dict[date, str] = {}
    for entry in hist:
        if not isinstance(entry, dict) or "date" not in entry or "status" not in entry:
            raise ValueError("Each history entry must be a dict with 'date' and 'status' keys.")

        entry_date = entry["date"]
        status = entry["status"]

        if not isinstance(entry_date, date) or isinstance(entry_date, datetime):
            raise ValueError(f"Invalid date '{entry_date}'. Expected datetime.date.")

        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{status}'. Expected WIN, LOSS, or MVD.")

        if entry_date in by_date:
            raise ValueError(f"Duplicate date '{entry_date}' in history.")

        by_date[entry_date] = status

    min_date = min(by_date)
    max_date = max(by_date)
    total_days = (max_date - min_date).days + 1

    timeline: list[tuple[date, str]] = []
    for offset in range(total_days):
        day_date = min_date + timedelta(days=offset)
        timeline.append((day_date, by_date.get(day_date, "LOSS")))

    return timeline


def streak(hist: list[dict]) -> dict:
    """Compute authoritative V1 streak metrics for a single domain's calendar-dated history.

    Unlogged calendar days between the earliest and latest recorded dates count as 'LOSS'.
    Resets current_streak to 0 on only two conditions:
      1. >= 2 LOSS outcomes within a rolling 4-calendar-day window.
      2. 3 consecutive calendar-day MVD outcomes (including across week boundaries).
    """
    timeline = _expand_calendar_history(hist)

    if not timeline:
        return {
            "current_streak": 0,
            "misses": 0,
            "misses_in_week": 0,
            "mvd_in_week": 0,
            "window_reset": False,
            "consecutive_mvd_warning": False,
        }

    current_streak = 0
    reset_point = 0
    consecutive_mvd = 0

    for i, (_, status) in enumerate(timeline):
        if status == "MVD":
            consecutive_mvd += 1
        else:
            consecutive_mvd = 0

        window_start = max(reset_point, i - 3)
        losses_in_window = sum(
            1 for _, day_status in timeline[window_start : i + 1]
            if day_status == "LOSS"
        )

        if losses_in_window >= 2 or consecutive_mvd >= 3:
            current_streak = 0
            reset_point = i + 1

        if status == "WIN":
            current_streak += 1

    return {
        "current_streak": current_streak,
        "misses": sum(1 for _, s in timeline if s == "LOSS"),
        "misses_in_week": sum(1 for _, s in timeline[-7:] if s == "LOSS"),
        "mvd_in_week": sum(1 for _, s in timeline[-7:] if s == "MVD"),
        "window_reset": sum(1 for _, s in timeline[-4:] if s == "LOSS") >= 2,
        "consecutive_mvd_warning": consecutive_mvd == 2,
    }
