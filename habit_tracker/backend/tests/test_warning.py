from datetime import date, timedelta

import pytest

from app.logic.warning import warn


def make_history(statuses: list[str], start: date = date(2026, 3, 2)) -> list[dict]:
    return [
        {"date": start + timedelta(days=i), "status": status}
        for i, status in enumerate(statuses)
    ]


def test_empty_history_raises():
    with pytest.raises(ValueError, match="no data"):
        warn([])


def test_no_losses_or_mvds():
    history = make_history(["WIN"] * 7)

    result = warn(history)

    assert result == {
        "weekly_misses": 0,
        "weekly_mvd": 0,
        "window_reset": False,
        "consecutive_mvd_warning": False,
    }


def test_weekly_loss_count_without_window_reset():
    history = make_history(["LOSS", "WIN", "LOSS", "WIN", "WIN", "WIN", "WIN"])

    result = warn(history)

    assert result["weekly_misses"] == 2
    assert result["window_reset"] is False


def test_weekly_mvd_count_without_consecutive_warning():
    history = make_history(["MVD", "WIN", "MVD", "WIN", "WIN", "WIN", "WIN"])

    result = warn(history)

    assert result["weekly_mvd"] == 2
    assert result["consecutive_mvd_warning"] is False


def test_two_losses_in_last_four_days_triggers_window_reset():
    history = make_history(["WIN", "LOSS", "WIN", "LOSS"])

    result = warn(history)

    assert result["window_reset"] is True
    assert result["consecutive_mvd_warning"] is False


def test_two_consecutive_mvds_ending_today_triggers_warning():
    history = make_history(["WIN", "WIN", "MVD", "MVD"])

    result = warn(history)

    assert result["weekly_mvd"] == 2
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is True


def test_two_consecutive_mvds_followed_by_win_clears_warning():
    history = make_history(["WIN", "MVD", "MVD", "WIN"])

    result = warn(history)

    assert result["weekly_mvd"] == 2
    assert result["consecutive_mvd_warning"] is False


def test_three_consecutive_mvds_is_reset_not_two_day_warning():
    history = make_history(["WIN", "MVD", "MVD", "MVD"])

    result = warn(history)

    assert result["weekly_mvd"] == 3
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_two_non_consecutive_mvds_in_last_four_days_do_not_warn():
    history = make_history(["WIN", "MVD", "WIN", "MVD"])

    result = warn(history)

    assert result["weekly_mvd"] == 2
    assert result["consecutive_mvd_warning"] is False


def test_loss_and_mvd_are_counted_separately():
    history = make_history(["LOSS", "MVD", "WIN", "WIN"])

    result = warn(history)

    assert result["weekly_misses"] == 1
    assert result["weekly_mvd"] == 1
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_unlogged_day_gap_treated_as_loss_triggers_window_reset():
    # Mar 2 WIN, Mar 3 LOSS, Mar 4 unlogged (LOSS), Mar 5 WIN
    history = [
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 3), "status": "LOSS"},
        {"date": date(2026, 3, 5), "status": "WIN"},
    ]

    result = warn(history)

    assert result["weekly_misses"] == 2
    assert result["window_reset"] is True


def test_unlogged_day_gap_breaks_consecutive_mvd_warning():
    # Mar 2 MVD, Mar 3 unlogged (LOSS), Mar 4 MVD
    history = [
        {"date": date(2026, 3, 2), "status": "MVD"},
        {"date": date(2026, 3, 4), "status": "MVD"},
    ]

    result = warn(history)

    assert result["weekly_misses"] == 1
    assert result["weekly_mvd"] == 2
    assert result["consecutive_mvd_warning"] is False


def test_duplicate_dates_and_invalid_status_rejected():
    with pytest.raises(ValueError, match="Duplicate date"):
        warn([
            {"date": date(2026, 3, 2), "status": "WIN"},
            {"date": date(2026, 3, 2), "status": "LOSS"},
        ])

    with pytest.raises(ValueError, match="Invalid status"):
        warn([{"date": date(2026, 3, 2), "status": "PAUSED"}])


def test_cross_week_two_consecutive_mvds_trigger_warning():
    # Sun 2026-03-08 (MVD) -> Mon 2026-03-09 (MVD)
    history = [
        {"date": date(2026, 3, 7), "status": "WIN"},
        {"date": date(2026, 3, 8), "status": "MVD"},
        {"date": date(2026, 3, 9), "status": "MVD"},
    ]

    result = warn(history)

    assert result["consecutive_mvd_warning"] is True
    assert result["window_reset"] is False


def test_entries_older_than_seven_calendar_days_excluded_from_weekly_counts():
    history = make_history(["LOSS", "MVD", "WIN", "WIN", "WIN", "WIN", "WIN", "WIN", "WIN"])

    result = warn(history)

    assert result["weekly_misses"] == 0
    assert result["weekly_mvd"] == 0
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_warn_end_date_trailing_unlogged_days_trigger_window_reset():
    # Mar 2 WIN, Mar 3 WIN; end_date = Mar 5 -> Mar 4 & Mar 5 unlogged (LOSS)
    history = make_history(["WIN", "WIN"], start=date(2026, 3, 2))

    result = warn(history, end_date=date(2026, 3, 5))

    assert result["weekly_misses"] == 2
    assert result["window_reset"] is True
    assert result["consecutive_mvd_warning"] is False


def test_warn_end_date_trailing_unlogged_day_breaks_consecutive_mvd_warning():
    # Mar 2 MVD, Mar 3 MVD; end_date = Mar 4 -> Mar 4 unlogged (LOSS)
    history = make_history(["MVD", "MVD"], start=date(2026, 3, 2))

    result = warn(history, end_date=date(2026, 3, 4))

    assert result["weekly_misses"] == 1
    assert result["weekly_mvd"] == 2
    assert result["window_reset"] is False
    assert result["consecutive_mvd_warning"] is False


def test_warn_end_date_at_or_before_max_date_does_not_truncate_history():
    history = make_history(["WIN", "MVD", "MVD"], start=date(2026, 3, 2))

    assert warn(history, end_date=date(2026, 3, 4)) == warn(history)
    assert warn(history, end_date=date(2026, 3, 2)) == warn(history)


def test_warn_empty_history_with_end_date_still_raises():
    with pytest.raises(ValueError, match="no data"):
        warn([], end_date=date(2026, 3, 5))


def test_warn_end_date_rejects_datetime():
    from datetime import datetime

    history = make_history(["WIN"], start=date(2026, 3, 2))

    with pytest.raises(ValueError, match="Invalid end_date"):
        warn(history, end_date=datetime(2026, 3, 5, 12, 0))


