from datetime import date, datetime, timedelta

VALID_STATUSES = ("WIN", "LOSS", "MVD")


def validate_history(hist: list[dict]) -> dict[date, str]:
    """Validate calendar-dated domain result records and return a date-to-status mapping."""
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

    return by_date


def expand_calendar_history(hist: list[dict]) -> list[str]:
    """Validate calendar-dated domain result records and expand unlogged gaps as 'LOSS'."""
    if not hist:
        return []

    by_date = validate_history(hist)
    min_date = min(by_date)
    max_date = max(by_date)
    total_days = (max_date - min_date).days + 1

    return [
        by_date.get(min_date + timedelta(days=offset), "LOSS")
        for offset in range(total_days)
    ]
