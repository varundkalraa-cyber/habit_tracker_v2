# streak breaks if we see 2 mvd/miss in 4day window
# streak is calculated in reverse until it breaks due to this rule above
def streak(hist):
    current_streak = 0
    reset_point = 0  # window can't look before this index

    for i in range(len(hist)):
        day = hist[i]

        window_start = max(reset_point, i - 3)  # <-- key change
        window = hist[window_start: i + 1]

        losses_in_window = len([x for x in window if x == "LOSS"])
        mvds_in_window   = len([x for x in window if x == "MVD"])

        if losses_in_window >= 2 or mvds_in_window >= 2:
            current_streak = 0
            reset_point = i + 1  # next day starts a clean window

        if day == "WIN":
            current_streak += 1
        elif day == "LOSS":
            pass
        elif day == "MVD":
            pass
        else:
            raise ValueError(
                f"Invalid value '{day}'. Expected WIN, LOSS, or MVD."
            )

    return {
        "current_streak": current_streak,
        "misses": len(
            [x for x in hist if x == "LOSS"]
        ),
        "misses_in_week": len(
            [x for x in hist[-7:] if x == "LOSS"]
        ),
        "mvd_in_week": len(
            [x for x in hist[-7:] if x == "MVD"]
        )
    }
