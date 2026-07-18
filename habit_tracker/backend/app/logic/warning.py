
def warn(hist: list):
    if not hist:
        raise ValueError("There is no data to load insights")

    # Count misses in last 4 days (for reset condition)
    recent_misses = sum([1 for i in hist[-4:] if i =='LOSS'])
    window_reset = recent_misses >= 2

    # Count misses in last 7 days (weekly misses)
    weekly_misses = sum([1 for i in hist[-7:] if i =='LOSS'])

    recent_mvd = sum([1 for i in hist[-4:] if i == 'MVD'])
    window_reset_mvd = recent_mvd >= 2

    weekly_mvd = sum([1 for i in hist[-7:] if i == 'MVD'])

    return {
        'weekly_misses': weekly_misses,
        'window_reset': window_reset,
        'weekly_mvd' : weekly_mvd,
        'window_reset_mvd' : window_reset_mvd
    }
# warninng.py
