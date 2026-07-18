# backend/tests/test_warning.py

import pytest
from app.logic.warning import warn

def test_warn():
    # Case 1: Two misses in a short window, should reset
    assert warn(['WIN', 'LOSS', 'WIN', 'LOSS']) == {
        'weekly_misses': 2,
        'window_reset': True,
        'weekly_mvd': 0,
        'window_reset_mvd': False
    }

    # Case 2: Two misses spread across the week, still triggers reset
    assert warn(['WIN', 'WIN', 'WIN', 'LOSS', 'WIN', 'LOSS', 'WIN']) == {
        'weekly_misses': 2,
        'window_reset': True,
        'weekly_mvd': 0,
        'window_reset_mvd': False
    }

    # Case 3: Single miss, no reset
    assert warn(['WIN', 'WIN', 'WIN', 'LOSS', 'WIN', 'WIN','WIN']) == {
        'weekly_misses': 1,
        'window_reset': False,
        'weekly_mvd': 0,
        'window_reset_mvd': False
    }

    # Case 4: Perfect streak, no misses
    assert warn(['WIN', 'WIN', 'WIN', 'WIN', 'WIN', 'WIN', 'WIN']) == {
        'weekly_misses': 0,
        'window_reset': False,
        'weekly_mvd': 0,
        'window_reset_mvd': False
    }

    # Case 5: Two misses but not consecutive, no reset
    assert warn(['LOSS', 'WIN', 'WIN', 'WIN', 'LOSS', 'WIN', 'WIN']) == {
        'weekly_misses': 2,
        'window_reset': False,
        'weekly_mvd': 0,
        'window_reset_mvd': False
    }

    # Case 6: Longer sequence with two misses, no reset
    assert warn(['WIN', 'WIN', 'WIN', 'LOSS', 'WIN', 'WIN', 'WIN', 'LOSS', 'WIN', 'WIN']) == {
        'weekly_misses': 2,
        'window_reset': False,
        'weekly_mvd': 0,
        'window_reset_mvd': False
    }

    assert warn(['WIN', 'MVD', 'WIN', 'LOSS', 'WIN', 'WIN', 'WIN', 'LOSS', 'WIN', 'WIN']) == {
        'weekly_misses': 2,
        'window_reset': False,
        'weekly_mvd': 0,
        'window_reset_mvd': False
    }

    assert warn(['WIN', 'LOSS', 'WIN', 'WIN', 'WIN', 'LOSS', 'WIN', 'WIN', 'MVD', 'MVD']) == {
        'weekly_misses': 1,
        'window_reset': False,
        'weekly_mvd': 2,
        'window_reset_mvd': True
    }

    with pytest.raises(ValueError):
        warn([])
