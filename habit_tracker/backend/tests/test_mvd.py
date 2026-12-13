from unittest.mock import patch

from app.logic.mvd import check_mvd_limit


def test_no_mvd_used():
    data = ["WIN", "LOSS", "WIN", "WIN"]

    with patch("app.logic.mvd.date") as mock_date:
        mock_date.today.return_value.weekday.return_value = 3  # Thursday

        result = check_mvd_limit(data)

    assert result == 2


def test_one_mvd_used():
    data = ["WIN", "MVD", "WIN", "LOSS"]

    with patch("app.logic.mvd.date") as mock_date:
        mock_date.today.return_value.weekday.return_value = 3

        result = check_mvd_limit(data)

    assert result == 1


def test_two_mvds_used():
    data = ["MVD", "WIN", "MVD", "WIN"]

    with patch("app.logic.mvd.date") as mock_date:
        mock_date.today.return_value.weekday.return_value = 3

        result = check_mvd_limit(data)

    assert result == 0


def test_more_than_two_mvds():
    data = ["MVD", "MVD", "MVD", "WIN"]

    with patch("app.logic.mvd.date") as mock_date:
        mock_date.today.return_value.weekday.return_value = 3

        result = check_mvd_limit(data)

    assert result == 0