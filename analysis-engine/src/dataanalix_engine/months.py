"""Files that are kept by months: one date, the first or the last day, stands for a whole month."""

import datetime as dt
from collections.abc import Iterable


def month(day: dt.date, before: int = 0) -> tuple[dt.date, dt.date]:
    """The first and the last day of a day's month, or of one so many months before."""
    count = day.year * 12 + day.month - 1 - before
    start, after = (dt.date(n // 12, n % 12 + 1, 1) for n in (count, count + 1))
    return start, after - dt.timedelta(days=1)


def one_for_each(days: Iterable[dt.date]) -> bool:
    """Whether each date stands for a month: then nothing in the file tells of days or weeks."""
    days = list(days)
    if len({(day.year, day.month) for day in days}) < 2:
        return False
    return all(day.day == 1 for day in days) or all(day == month(day)[1] for day in days)
