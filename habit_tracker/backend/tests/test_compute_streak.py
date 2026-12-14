from datetime import date, timedelta

import pytest

from app.logic.compute_streak import streak


def make_history(statuses: list[str], start: date = date(2026, 3, 2)) -> list[dict]:
    return [
        {"date": start + timedelta(days=i), "status": status}
        for i, status in enumerate(statuses)
    ]


def test_empty_history():
    result = streak([])

    assert result == {
        "current_streak": 0,
        "misses": 0,
        "misses_in_week": 0,
        "mvd_in_week": 0,
        "window_reset": False,
        "consecutive_mvd_warning": False,
    }


def test_all_wins():
    history = make_history(["WIN", "WIN", "WIN", "WIN", "WIN"])

    result = streak(history)

    assert result["current_streak"] == 5
    assert result["misses"] == 0
    assert result["misses_in_week"] == 0
    assert result["mvd_in_week"] == 0
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_unsorted_entries_are_sorted_chronologically():
    history = [
        {"date": date(2026, 3, 4), "status": "WIN"},
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 3), "status": "LOSS"},
    ]

    result = streak(history)

    assert result["current_streak"] == 2
    assert result["misses"] == 1
    assert result["window_reset"] is False


def test_duplicate_dates_raise_error():
    history = [
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 2), "status": "LOSS"},
    ]

    with pytest.raises(ValueError, match="Duplicate date"):
        streak(history)


def test_invalid_status_raises_error():
    history = make_history(["WIN", "PAUSED"])

    with pytest.raises(ValueError, match="Invalid"):
        streak(history)


def test_single_loss_pauses_streak_without_reset():
    history = make_history(["WIN", "LOSS", "WIN"])

    result = streak(history)

    assert result["current_streak"] == 2
    assert result["misses"] == 1
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_single_mvd_pauses_streak_without_reset_or_warning():
    history = make_history(["WIN", "MVD", "WIN"])

    result = streak(history)

    assert result["current_streak"] == 2
    assert result["misses"] == 0
    assert result["mvd_in_week"] == 1
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_loss_and_mvd_within_four_days_pause_without_reset():
    history = make_history(["WIN", "LOSS", "WIN", "MVD", "WIN"])

    result = streak(history)

    assert result["current_streak"] == 3
    assert result["misses"] == 1
    assert result["mvd_in_week"] == 1
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_two_losses_within_four_days_trigger_window_reset():
    history = make_history(["WIN", "LOSS", "WIN", "LOSS", "WIN"])

    result = streak(history)

    assert result["current_streak"] == 1
    assert result["misses"] == 2
    assert result["window_reset"] is True
    assert result["consecutive_mvd_warning"] is False


def test_two_losses_outside_four_day_window_do_not_reset():
    history = make_history(["LOSS", "WIN", "WIN", "WIN", "LOSS", "WIN"])

    result = streak(history)

    assert result["current_streak"] == 4
    assert result["misses"] == 2
    assert result["window_reset"] is False


def test_two_consecutive_mvds_warn_without_resetting_streak():
    history = make_history(["WIN", "WIN", "MVD", "MVD"])

    result = streak(history)

    assert result["current_streak"] == 2
    assert result["mvd_in_week"] == 2
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is True


def test_two_non_consecutive_mvds_within_four_days_do_not_reset_or_warn():
    history = make_history(["WIN", "MVD", "WIN", "MVD", "WIN"])

    result = streak(history)

    assert result["current_streak"] == 3
    assert result["mvd_in_week"] == 2
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_three_consecutive_mvds_across_week_boundary_reset_streak():
    # 2026-03-07 Sat (WIN), 2026-03-08 Sun (MVD), 2026-03-09 Mon (MVD), 2026-03-10 Tue (MVD)
    history = [
        {"date": date(2026, 3, 7), "status": "WIN"},
        {"date": date(2026, 3, 8), "status": "MVD"},
        {"date": date(2026, 3, 9), "status": "MVD"},
        {"date": date(2026, 3, 10), "status": "MVD"},
    ]

    result = streak(history)

    assert result["current_streak"] == 0
    assert result["mvd_in_week"] == 3
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_unlogged_day_gap_treated_as_loss_triggers_four_day_reset():
    # Mar 2 WIN, Mar 3 LOSS, Mar 4 unlogged (LOSS), Mar 5 WIN
    history = [
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 3), "status": "LOSS"},
        {"date": date(2026, 3, 5), "status": "WIN"},
    ]

    result = streak(history)

    assert result["current_streak"] == 1
    assert result["misses"] == 2
    assert result["misses_in_week"] == 2
    assert result["window_reset"] is True


def test_unlogged_day_gap_breaks_consecutive_mvd_sequence():
    # Mar 2 WIN, Mar 3 MVD, Mar 4 unlogged (LOSS), Mar 5 MVD, Mar 6 MVD
    history = [
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 3), "status": "MVD"},
        {"date": date(2026, 3, 5), "status": "MVD"},
        {"date": date(2026, 3, 6), "status": "MVD"},
    ]

    result = streak(history)

    assert result["current_streak"] == 1
    assert result["misses"] == 1
    assert result["mvd_in_week"] == 3
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is True


def test_trailing_seven_calendar_day_counts():
    history = make_history([
        "LOSS",
        "MVD",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "LOSS",
        "MVD",
    ])

    result = streak(history)

    assert result["misses"] == 2
    assert result["misses_in_week"] == 1
    assert result["mvd_in_week"] == 1


def test_trailing_seven_calendar_day_counts_include_unlogged_gaps():
    # Mar 1 LOSS (outside trailing 7 days Mar 4..Mar 10),
    # Mar 8 & Mar 9 unlogged -> 2 LOSSes inside trailing 7 days
    history = [
        {"date": date(2026, 3, 1), "status": "LOSS"},
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 3), "status": "WIN"},
        {"date": date(2026, 3, 4), "status": "WIN"},
        {"date": date(2026, 3, 5), "status": "MVD"},
        {"date": date(2026, 3, 6), "status": "WIN"},
        {"date": date(2026, 3, 7), "status": "WIN"},
        {"date": date(2026, 3, 10), "status": "WIN"},
    ]

    result = streak(history)

    assert result["misses"] == 3
    assert result["misses_in_week"] == 2
    assert result["mvd_in_week"] == 1


def test_invalid_record_shape_and_datetime_raise_error():
    from datetime import datetime

    with pytest.raises(ValueError, match="dict"):
        streak([{"date": date(2026, 3, 2)}])

    with pytest.raises(ValueError, match="Invalid date"):
        streak([{"date": datetime(2026, 3, 2, 12, 0), "status": "WIN"}])


def test_end_date_two_trailing_unlogged_days_resets_streak():
    # Mar 2 WIN, Mar 3 WIN, Mar 4 WIN; end_date = Mar 6 -> Mar 5 & Mar 6 unlogged (LOSS)
    history = make_history(["WIN", "WIN", "WIN"], start=date(2026, 3, 2))

    result = streak(history, end_date=date(2026, 3, 6))

    assert result["current_streak"] == 0
    assert result["misses"] == 2
    assert result["misses_in_week"] == 2
    assert result["window_reset"] is True
    assert result["consecutive_mvd_warning"] is False


def test_end_date_single_trailing_unlogged_day_pauses_streak():
    # Mar 2 WIN, Mar 3 WIN, Mar 4 WIN; end_date = Mar 5 -> Mar 5 unlogged (LOSS)
    history = make_history(["WIN", "WIN", "WIN"], start=date(2026, 3, 2))

    result = streak(history, end_date=date(2026, 3, 5))

    assert result["current_streak"] == 3
    assert result["misses"] == 1
    assert result["misses_in_week"] == 1
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_end_date_trailing_unlogged_day_breaks_consecutive_mvd_warning():
    # Mar 2 WIN, Mar 3 MVD, Mar 4 MVD; end_date = Mar 5 -> Mar 5 unlogged (LOSS)
    history = make_history(["WIN", "MVD", "MVD"], start=date(2026, 3, 2))

    result = streak(history, end_date=date(2026, 3, 5))

    assert result["current_streak"] == 1
    assert result["misses"] == 1
    assert result["mvd_in_week"] == 2
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_end_date_at_or_before_max_date_does_not_truncate_history():
    history = make_history(["WIN", "WIN", "WIN"], start=date(2026, 3, 2))

    assert streak(history, end_date=date(2026, 3, 4)) == streak(history)
    assert streak(history, end_date=date(2026, 3, 2)) == streak(history)


def test_end_date_with_empty_history_returns_zeros():
    result = streak([], end_date=date(2026, 3, 6))

    assert result == {
        "current_streak": 0,
        "misses": 0,
        "misses_in_week": 0,
        "mvd_in_week": 0,
        "window_reset": False,
        "consecutive_mvd_warning": False,
    }


def test_end_date_rejects_datetime():
    from datetime import datetime

    history = make_history(["WIN"], start=date(2026, 3, 2))

    with pytest.raises(ValueError, match="Invalid end_date"):
        streak(history, end_date=datetime(2026, 3, 5, 12, 0))

    with pytest.raises(ValueError, match="Invalid end_date"):
        streak([], end_date=datetime(2026, 3, 5, 12, 0))


