from datetime import date, datetime, timedelta

VALID_STATUSES = ("WIN", "LOSS", "MVD")


def _validate_and_expand_history(hist: list[dict]) -> list[str]:
    """Validate calendar-dated domain result records and expand unlogged gaps as 'LOSS'."""
    if not hist:
        return []

    by_date: dict[date, str] = {}
    for record in hist:
        if not isinstance(record, dict) or "date" not in record or "status" not in record:
            raise ValueError("Each history record must be a dict with 'date' and 'status' keys.")

        record_date = record["date"]
        status = record["status"]

        if not isinstance(record_date, date) or isinstance(record_date, datetime):
            raise ValueError(f"Invalid date '{record_date}'. Expected datetime.date.")

        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{status}'. Expected WIN, LOSS, or MVD.")

        if record_date in by_date:
            raise ValueError(f"Duplicate date '{record_date}' in history.")

        by_date[record_date] = status

    min_date = min(by_date)
    max_date = max(by_date)
    total_days = (max_date - min_date).days + 1

    return [
        by_date.get(min_date + timedelta(days=offset), "LOSS")
        for offset in range(total_days)
    ]


def streak(hist: list[dict]) -> dict:
    """Compute authoritative V1 streak metrics for a single domain's calendar-dated history.

    Unlogged calendar days between the earliest and latest recorded dates count as 'LOSS'.
    Resets current_streak to 0 on only two conditions:
      1. >= 2 LOSS outcomes within a rolling 4-calendar-day window.
      2. 3 consecutive calendar-day MVD outcomes (including across week boundaries).
    """
    timeline = _validate_and_expand_history(hist)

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

    for i, status in enumerate(timeline):
        if status == "MVD":
            consecutive_mvd += 1
        else:
            consecutive_mvd = 0

        window_start = max(reset_point, i - 3)
        losses_in_window = timeline[window_start : i + 1].count("LOSS")

        if losses_in_window >= 2 or consecutive_mvd >= 3:
            current_streak = 0
            reset_point = i + 1

        if status == "WIN":
            current_streak += 1

    trailing_week = timeline[-7:]
    trailing_window = timeline[-4:]

    return {
        "current_streak": current_streak,
        "misses": timeline.count("LOSS"),
        "misses_in_week": trailing_week.count("LOSS"),
        "mvd_in_week": trailing_week.count("MVD"),
        "window_reset": trailing_window.count("LOSS") >= 2,
        "consecutive_mvd_warning": consecutive_mvd == 2,
    }
