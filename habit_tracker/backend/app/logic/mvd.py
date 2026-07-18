# objective : To assure if we can still use mvd or not.
# cases where we cannot use mvd : 1. It cannot be used as an excuse. (aka use reason parameter)
# Hard limit mvd usage to 2 per 7 days
# 2 mvds in row warning. 3rd becomes streak breaker.
# ["MVD", "LOSS", "MVD"] = decay pattern warning set and next 3 days should be wins

# we get data from streak as [win, loss, mvd] for each habit.

from datetime import date
def check_mvd_limit(data):
    today = date.today().weekday()

    week = data[-(today + 1):]

    used_mvd = len([i for i in week if i == 'MVD'])
    if used_mvd >= 2:
        return 0
    else:
        return 2 - used_mvd

# This function returns mvds that remain for every domain.