# Streak is calculated separately for each domain.
#
# Rule:
# If 2 non-WIN results (LOSS or MVD) occur within a
# 4-day window, the streak resets.
#
# Example:
# WIN -> LOSS -> WIN -> MVD
#              ^          ^
#        2 non-WIN results
#        within 4 days
#        -> streak resets


def streak(hist):
    current_streak = 0
    reset_point = 0  # The sliding window cannot look before this point.

    for i in range(len(hist)):
        day = hist[i]

        # Look at the current day + previous 3 days.
        # reset_point prevents already-reset days from being
        # considered in a new window.
        window_start = max(reset_point, i - 3)
        window = hist[window_start:i + 1]

        # LOSS and MVD are both considered non-WIN results.
        non_wins_in_window = sum(
            1 for result in window
            if result in ("LOSS", "MVD")
        )

        # Two non-WIN results within the 4-day window
        # break the streak.
        if non_wins_in_window >= 2:
            current_streak = 0
            reset_point = i + 1

        # Only WIN increases the streak.
        if day == "WIN":
            current_streak += 1

        elif day in ("LOSS", "MVD"):
            pass

        else:
            raise ValueError(
                f"Invalid value '{day}'. Expected WIN, LOSS, or MVD."
            )

    return {
        "current_streak": current_streak,

        # Total LOSS count in the entire history.
        "misses": sum(
            1 for result in hist
            if result == "LOSS"
        ),

        # LOSS count in the most recent 7 days.
        "misses_in_week": sum(
            1 for result in hist[-7:]
            if result == "LOSS"
        ),

        # MVD count in the most recent 7 days.
        "mvd_in_week": sum(
            1 for result in hist[-7:]
            if result == "MVD"
        )
    }