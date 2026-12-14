from datetime import date

from app.logic.history import expand_calendar_history, validate_date


def warn(hist: list[dict], end_date: date | None = None) -> dict:
    """Evaluate authoritative V1 warning insights for a domain's calendar-dated history."""
    if end_date is not None:
        validate_date(end_date, "end_date")

    if not hist:
        raise ValueError("There is no data to load insights")

    timeline = expand_calendar_history(hist, end_date=end_date)
    trailing_week = timeline[-7:]
    trailing_window = timeline[-4:]

    consecutive_mvd = 0
    for status in reversed(timeline):
        if status == "MVD":
            consecutive_mvd += 1
        else:
            break

    return {
        "weekly_misses": trailing_week.count("LOSS"),
        "weekly_mvd": trailing_week.count("MVD"),
        "window_reset": trailing_window.count("LOSS") >= 2,
        "consecutive_mvd_warning": consecutive_mvd == 2,
    }
