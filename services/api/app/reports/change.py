"""Whether sales changed, or only went up and down as they always do.

No two weeks are alike, so the last one is always above or below the first. A report says that
sales rose or fell only when the difference is one that chance alone would seldom make. What it
compares is easy to check by hand: the last weeks with as many before them.
"""

import datetime as dt
import math
from dataclasses import dataclass
from statistics import fmean

from dataanalix_engine.analytics.timeseries import next_period

# The first or the last period counts as whole when at most this share of it has no data.
MISSING = 0.1
# Fewer periods than this say nothing about a change. Days are compared by whole weeks.
FEWEST = 5
# A smaller change than this is not worth telling, however certain it is.
WORTH = 5.0
# Student's t that chance passes once in fifty cases, for 1, 2, … 30 degrees of freedom.
_T = (
    31.82, 6.965, 4.541, 3.747, 3.365, 3.143, 2.998, 2.896, 2.821, 2.764,
    2.718, 2.681, 2.650, 2.624, 2.602, 2.583, 2.567, 2.552, 2.539, 2.528,
    2.518, 2.508, 2.500, 2.492, 2.485, 2.479, 2.473, 2.467, 2.462, 2.457,
)  # fmt: skip


@dataclass(frozen=True)
class Change:
    count: int  # how many periods are compared with as many before them
    percent: float
    clear: bool  # more than chance


def whole(trend: dict) -> list[dict]:
    """The points of the periods that the file covers from end to end, in order."""
    points, period = trend["points"], trend["period"]
    first, last = _day(trend.get("first")), _day(trend.get("last"))
    if not points or period == "day" or first is None or last is None:
        return list(points)

    def missing(label: str) -> float:
        start = _start(label, period)
        days = (_start(next_period(label, period), period) - start).days
        before, after = (first - start).days, days - 1 - (last - start).days
        return (max(before, 0) + max(after, 0)) / days

    edges = {0, len(points) - 1}
    return [
        point
        for at, point in enumerate(points)
        if at not in edges or missing(point["label"]) <= MISSING
    ]


def lately(points: list[dict], period: str) -> Change | None:
    """The later half of the periods against as many before them; None when there are too few."""
    values = [float(point["value"] or 0) for point in points]
    # The same days of the week are compared with each other: a Sunday is not a Monday.
    half = len(values) // 14 * 7 if period == "day" else len(values) // 2
    if not half or len(values) < FEWEST:
        return None
    before, after = values[-2 * half : -half], values[-half:]
    if sum(before) <= 0:
        return None
    percent = (sum(after) - sum(before)) / sum(before) * 100
    if period == "day":
        t, freedom = _paired([b - a for a, b in zip(before, after, strict=True)])
    else:
        t, freedom = _slope(values)
    clear = abs(percent) >= WORTH and t * percent > 0 and abs(t) >= _T[min(freedom, len(_T)) - 1]
    return Change(half, percent, clear)


def _paired(differences: list[float]) -> tuple[float, int]:
    n, mean = len(differences), fmean(differences)
    error = math.sqrt(sum((d - mean) ** 2 for d in differences) / (n - 1) / n)
    return _ratio(mean, error), n - 1


def _slope(values: list[float]) -> tuple[float, int]:
    """How many times larger the slope of the line through the values is than its error."""
    n, middle, mean = len(values), (len(values) - 1) / 2, fmean(values)
    spread = sum((x - middle) ** 2 for x in range(n))
    slope = sum((x - middle) * (y - mean) for x, y in enumerate(values)) / spread
    left = sum((y - mean - slope * (x - middle)) ** 2 for x, y in enumerate(values))
    return _ratio(slope, math.sqrt(left / (n - 2) / spread)), n - 2


def _ratio(size: float, error: float) -> float:
    return size / error if error else math.copysign(math.inf, size) if size else 0.0


def _day(moment: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(moment)[:10])
    except ValueError:
        return None


def _start(label: str, period: str) -> dt.date:
    year = int(label[:4])
    if period == "week":
        return dt.date.fromisocalendar(year, int(label[-2:]), 1)
    if period == "month":
        return dt.date(year, int(label[5:7]), 1)
    if period == "quarter":
        return dt.date(year, int(label[-1]) * 3 - 2, 1)
    return dt.date(year, 1, 1)
