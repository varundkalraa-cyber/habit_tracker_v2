from datetime import date

import pytest

from app.logic.mvd import check_mvd_limit


def test_empty_history_returns_full_allowance():
    assert check_mvd_limit([], today=date(2026, 3, 5)) == 2


def test_no_mvd_used_in_current_week():
    # Week of Mon 2026-03-02 .. Sun 2026-03-08; reference Thu 2026-03-05
    data = [
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 3), "status": "LOSS"},
        {"date": date(2026, 3, 4), "status": "WIN"},
        {"date": date(2026, 3, 5), "status": "WIN"},
    ]

    assert check_mvd_limit(data, today=date(2026, 3, 5)) == 2


def test_one_mvd_used_in_current_week():
    data = [
        {"date": date(2026, 3, 2), "status": "WIN"},
        {"date": date(2026, 3, 3), "status": "MVD"},
        {"date": date(2026, 3, 4), "status": "WIN"},
        {"date": date(2026, 3, 5), "status": "LOSS"},
    ]

    assert check_mvd_limit(data, today=date(2026, 3, 5)) == 1


def test_two_mvds_exhaust_weekly_cap_mid_week():
    data = [
        {"date": date(2026, 3, 2), "status": "MVD"},
        {"date": date(2026, 3, 3), "status": "WIN"},
        {"date": date(2026, 3, 4), "status": "MVD"},
        {"date": date(2026, 3, 5), "status": "WIN"},
    ]

    assert check_mvd_limit(data, today=date(2026, 3, 5)) == 0


def test_more_than_two_mvds_clamps_to_zero():
    data = [
        {"date": date(2026, 3, 2), "status": "MVD"},
        {"date": date(2026, 3, 3), "status": "MVD"},
        {"date": date(2026, 3, 4), "status": "MVD"},
    ]

    assert check_mvd_limit(data, today=date(2026, 3, 5)) == 0


def test_monday_resets_weekly_cap_ignoring_prior_week_mvds():
    # Sun 2026-03-08 & Sat 2026-03-07 were in prior week; Mon 2026-03-09 starts fresh week
    data = [
        {"date": date(2026, 3, 7), "status": "MVD"},
        {"date": date(2026, 3, 8), "status": "MVD"},
        {"date": date(2026, 3, 9), "status": "WIN"},
    ]

    assert check_mvd_limit(data, today=date(2026, 3, 8)) == 0
    assert check_mvd_limit(data, today=date(2026, 3, 9)) == 2


def test_cross_week_consecutive_mvds_reset_weekly_count_on_monday():
    # Sun 2026-03-08 (MVD), Mon 2026-03-09 (MVD), Tue 2026-03-10 (MVD)
    # Weekly cap resets on Monday independently of consecutive-day streak rule
    data = [
        {"date": date(2026, 3, 8), "status": "MVD"},
        {"date": date(2026, 3, 9), "status": "MVD"},
        {"date": date(2026, 3, 10), "status": "MVD"},
    ]

    assert check_mvd_limit(data, today=date(2026, 3, 8)) == 1
    assert check_mvd_limit(data, today=date(2026, 3, 9)) == 1
    assert check_mvd_limit(data, today=date(2026, 3, 10)) == 0


def test_entries_after_reference_today_are_ignored():
    data = [
        {"date": date(2026, 3, 2), "status": "MVD"},
        {"date": date(2026, 3, 6), "status": "MVD"},
    ]

    assert check_mvd_limit(data, today=date(2026, 3, 4)) == 1


def test_unlogged_gaps_do_not_consume_mvd_allowance():
    # Mon MVD, Tue/Wed unlogged, Thu WIN -> only 1 MVD used
    data = [
        {"date": date(2026, 3, 2), "status": "MVD"},
        {"date": date(2026, 3, 5), "status": "WIN"},
    ]

    assert check_mvd_limit(data, today=date(2026, 3, 5)) == 1


def test_invalid_inputs_rejected():
    with pytest.raises(ValueError, match="Duplicate date"):
        check_mvd_limit(
            [
                {"date": date(2026, 3, 2), "status": "MVD"},
                {"date": date(2026, 3, 2), "status": "WIN"},
            ],
            today=date(2026, 3, 5),
        )

    with pytest.raises(ValueError, match="Invalid status"):
        check_mvd_limit(
            [{"date": date(2026, 3, 2), "status": "INVALID"}],
            today=date(2026, 3, 5),
        )


def test_default_today_uses_current_date():
    assert check_mvd_limit([{"date": date.today(), "status": "MVD"}]) == 1


def test_datetime_today_is_rejected():
    from datetime import datetime

    with pytest.raises(ValueError, match="Invalid today"):
        check_mvd_limit([], today=datetime(2026, 3, 5, 10, 0))

