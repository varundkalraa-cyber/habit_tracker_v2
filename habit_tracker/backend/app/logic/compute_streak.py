from datetime import date

from app.logic.history import expand_calendar_history


def streak(hist: list[dict], end_date: date | None = None) -> dict:
    """Compute authoritative V1 streak metrics for a single domain's calendar-dated history.

    Unlogged calendar days between the earliest and latest recorded dates (and trailing
    through end_date when provided and greater than the latest recorded date) count as 'LOSS'.
    Resets current_streak to 0 on only two conditions:
      1. >= 2 LOSS outcomes within a rolling 4-calendar-day window.
      2. 3 consecutive calendar-day MVD outcomes (including across week boundaries).
    """
    timeline = expand_calendar_history(hist, end_date=end_date)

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
