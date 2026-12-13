import pytest

from app.logic.compute_streak import streak


def test_empty_history():
    result = streak([])

    assert result["current_streak"] == 0
    assert result["misses"] == 0
    assert result["misses_in_week"] == 0
    assert result["mvd_in_week"] == 0


def test_all_wins():
    history = ["WIN", "WIN", "WIN", "WIN", "WIN"]

    result = streak(history)

    assert result["current_streak"] == 5
    assert result["misses"] == 0
    assert result["misses_in_week"] == 0
    assert result["mvd_in_week"] == 0


def test_win_loss_win():
    history = ["WIN", "LOSS", "WIN"]

    result = streak(history)

    # LOSS does not increase the streak.
    # The following WIN continues the streak.
    assert result["current_streak"] == 2
    assert result["misses"] == 1


def test_two_losses_within_four_days_reset():
    history = ["WIN", "LOSS", "WIN", "LOSS", "WIN"]

    result = streak(history)

    # Two LOSS results occur within the same 4-day window.
    # Streak resets on the second LOSS.
    # The final WIN starts a new streak.
    assert result["current_streak"] == 1


def test_two_mvds_within_four_days_reset():
    history = ["WIN", "MVD", "WIN", "MVD", "WIN"]

    result = streak(history)

    # Two MVD results within 4 days reset the streak.
    assert result["current_streak"] == 1


def test_loss_and_mvd_within_four_days_reset():
    history = ["WIN", "LOSS", "WIN", "MVD", "WIN"]

    result = streak(history)

    # LOSS + MVD = 2 non-WIN results.
    # They occur inside the same 4-day window.
    assert result["current_streak"] == 1


def test_non_wins_outside_four_day_window_do_not_reset():
    history = ["LOSS", "WIN", "WIN", "WIN", "WIN"]

    result = streak(history)

    # The LOSS is now outside the most recent 4-day window.
    # Therefore it does not reset the streak.
    assert result["current_streak"] == 4


def test_weekly_loss_count():
    history = [
        "LOSS",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "LOSS"
    ]

    result = streak(history)

    # Last 7 days contain only the final LOSS.
    assert result["misses"] == 2
    assert result["misses_in_week"] == 1


def test_weekly_mvd_count():
    history = [
        "MVD",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "MVD"
    ]

    result = streak(history)

    # Last 7 days contain only the final MVD.
    assert result["mvd_in_week"] == 1


def test_invalid_status_raises_error():
    history = ["WIN", "PAUSED"]

    with pytest.raises(ValueError):
        streak(history)