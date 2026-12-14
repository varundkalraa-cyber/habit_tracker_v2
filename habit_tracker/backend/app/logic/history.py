from datetime import date, datetime, timedelta

VALID_STATUSES = ("WIN", "LOSS", "MVD")


def validate_date(value: object, field_name: str = "date") -> date:
    """Ensure value is a datetime.date (and not a datetime.datetime)."""
    if not isinstance(value, date) or isinstance(value, datetime):
        raise ValueError(f"Invalid {field_name} '{value}'. Expected datetime.date.")
    return value


def validate_history(hist: list[dict]) -> dict[date, str]:
    """Validate calendar-dated domain result records and return a date-to-status mapping."""
    by_date: dict[date, str] = {}
    for record in hist:
        if not isinstance(record, dict) or "date" not in record or "status" not in record:
            raise ValueError("Each history record must be a dict with 'date' and 'status' keys.")

        record_date = validate_date(record["date"], "date")
        status = record["status"]

        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{status}'. Expected WIN, LOSS, or MVD.")

        if record_date in by_date:
            raise ValueError(f"Duplicate date '{record_date}' in history.")

        by_date[record_date] = status

    return by_date


def expand_calendar_history(
    hist: list[dict],
    end_date: date | None = None,
) -> list[str]:
    """Validate calendar-dated domain result records and expand unlogged gaps as 'LOSS'."""
    validated_end_date = validate_date(end_date, "end_date") if end_date is not None else None

    if not hist:
        return []

    by_date = validate_history(hist)
    min_date = min(by_date)
    max_date = max(by_date)
    effective_end_date = (
        validated_end_date
        if validated_end_date is not None and validated_end_date > max_date
        else max_date
    )
    total_days = (effective_end_date - min_date).days + 1

    return [
        by_date.get(min_date + timedelta(days=offset), "LOSS")
        for offset in range(total_days)
    ]
