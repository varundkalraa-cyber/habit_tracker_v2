from app.logic.compute_streak import streak

def test_win():
    assert streak(['WIN', 'WIN', 'WIN', 'WIN', 'WIN', 'WIN', 'WIN']) == {'current_streak' : 7, 'misses' : 0, 'misses_in_week' : 0, 'mvd_in_week' : 0}
    assert streak(['WIN', 'WIN', 'WIN', 'MVD', 'MVD', 'WIN', 'WIN']) == {'current_streak': 2, 'misses': 0, 'misses_in_week' : 0,'mvd_in_week' :2}
    assert streak(['WIN', 'WIN', 'WIN', 'WIN', 'WIN', 'WIN', 'LOSS']) == {'current_streak': 6, 'misses': 1, 'misses_in_week' : 1,'mvd_in_week' :0}
    assert streak(['WIN', 'WIN', 'WIN', 'WIN', 'WIN', 'LOSS', 'LOSS']) == {'current_streak': 0, 'misses': 2, 'misses_in_week' : 2, 'mvd_in_week' :0}
    assert streak(['WIN', 'WIN', 'WIN', 'WIN', 'WIN', 'LOSS', 'LOSS']) == {'current_streak': 0, 'misses': 2,'misses_in_week' : 2, 'mvd_in_week' :0}
    assert streak(['LOSS', 'LOSS', 'WIN', 'WIN', 'WIN', 'WIN', 'LOSS', 'WIN', 'MVD']) == {'current_streak': 5, 'misses': 3,'misses_in_week': 1, 'mvd_in_week' :1}

def test_default():
    assert streak(['WIN']) == {'current_streak': 1, 'misses': 0, 'misses_in_week' : 0, 'mvd_in_week' : 0}
#    import pytest
#    with pytest.raises(ValueError):
#        streak([])