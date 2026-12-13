import pytest

from app.logic.warning import warn


def test_empty_history():
    with pytest.raises(ValueError):
        warn([])


def test_no_losses_or_mvds():
    history = [
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "WIN",
        "WIN"
    ]

    result = warn(history)

    assert result["weekly_misses"] == 0
    assert result["weekly_mvd"] == 0
    assert result["window_reset"] is False
    assert result["window_reset_mvd"] is False


def test_weekly_loss_count():
    history = [
        "LOSS",
        "WIN",
        "LOSS",
        "WIN",
        "WIN",
        "WIN",
        "WIN"
    ]

    result = warn(history)

    assert result["weekly_misses"] == 2
    assert result["window_reset"] is False

def test_weekly_mvd_count():
    history = [
        "MVD",
        "WIN",
        "MVD",
        "WIN",
        "WIN",
        "WIN",
        "WIN"
    ]

    result = warn(history)

    assert result["weekly_mvd"] == 2
    assert result["window_reset_mvd"] is False

def test_two_losses_in_last_four_days():
    history = [
        "WIN",
        "LOSS",
        "WIN",
        "LOSS"
    ]

    result = warn(history)

    assert result["window_reset"] is True


def test_two_mvds_in_last_four_days():
    history = [
        "WIN",
        "MVD",
        "WIN",
        "MVD"
    ]

    result = warn(history)

    assert result["window_reset_mvd"] is True


def test_two_losses_outside_last_four_days():
    history = [
        "LOSS",
        "WIN",
        "WIN",
        "WIN",
        "WIN"
    ]

    result = warn(history)

    assert result["weekly_misses"] == 1
    assert result["window_reset"] is False


def test_two_mvds_outside_last_four_days():
    history = [
        "MVD",
        "WIN",
        "WIN",
        "WIN",
        "WIN"
    ]

    result = warn(history)

    assert result["weekly_mvd"] == 1
    assert result["window_reset_mvd"] is False


def test_loss_and_mvd_are_counted_separately():
    history = [
        "LOSS",
        "MVD",
        "WIN",
        "WIN"
    ]

    result = warn(history)

    # One LOSS is not enough to trigger the LOSS warning.
    assert result["weekly_misses"] == 1
    assert result["window_reset"] is False

    # One MVD is not enough to trigger the MVD warning.
    assert result["weekly_mvd"] == 1
    assert result["window_reset_mvd"] is False