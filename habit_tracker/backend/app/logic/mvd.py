from datetime import date, timedelta

from app.logic.history import validate_date, validate_history

WEEKLY_MVD_CAP = 2


def check_mvd_limit(data: list[dict], today: date | None = None) -> int:
    """Return remaining MVDs (0, 1, or 2) for a domain in the Monday–Sunday week ending on today."""
    ref_date = date.today() if today is None else validate_date(today, "today")

    by_date = validate_history(data)
    monday = ref_date - timedelta(days=ref_date.weekday())

    used_mvd = sum(
        1
        for record_date, status in by_date.items()
        if status == "MVD" and monday <= record_date <= ref_date
    )

    return max(0, WEEKLY_MVD_CAP - used_mvd)
