"""What an analyst reads from daily totals and from totals by goods.

Pure functions of numbers that the engine calculated and the verifier checked. Nothing here reads
the file. Every rule is simple enough to be checked by hand, and says nothing when there is too
little to go by.
"""

import datetime as dt
from statistics import fmean, median

from dataanalix_engine.analytics.loading import period_key
from dataanalix_engine.analytics.timeseries import next_period
from dataanalix_engine.months import one_for_each

DAY = dt.timedelta(days=1)
# How long the later part of a file is that is compared with as much before it: whole weeks, so
# that Sundays stand against Sundays.
STRETCHES = (28, 14, 7)
A_SHARE, B_SHARE = 80.0, 95.0
FEW_GOODS = 10  # with fewer there is nothing to sort
FORECAST_WEEKS = 4  # the same weekday of so many weeks is averaged
FORECAST_ERROR = 40.0  # percent; a method that has been further off is not shown

Daily = dict[dt.date, tuple[float, int]]  # what a day brought, and from how many rows


def days(series: list[dict]) -> Daily:
    """The engine's daily trend: every day from the first to the last, those without sales too."""
    return {
        dt.date.fromisoformat(p["period"]): (float(p["result"] or 0), int(p["rows"]))
        for p in series
    }


def between(daily: Daily, first: dt.date, last: dt.date) -> Daily:
    return {day: found for day, found in daily.items() if first <= day <= last}


def stretch(first: dt.date, last: dt.date) -> int | None:
    """How many days at the end can be compared with as many before them."""
    length = (last - first).days + 1
    return next((n for n in STRETCHES if 2 * n <= length), None)


def by_months(daily: Daily) -> bool:
    return one_for_each(day for day, (_, rows) in daily.items() if rows)


def series(daily: Daily, period: str) -> list[dict]:
    """The days added up by weeks or months. A period that the file covers only in part is marked:
    it is always a low one and tells nothing."""
    if not daily:
        return []
    first, last = min(daily), max(daily)
    found: dict[str, list] = {}
    for day in sorted(daily):
        value, rows = daily[day]
        place = found.setdefault(period_key(day.isoformat(), period), [0.0, 0])
        place[0] += value
        place[1] += rows
    points = [{"label": k, "value": v, "rows": n, "partial": False} for k, (v, n) in found.items()]
    if period != "day":
        points[0]["partial"] = _start(points[0]["label"], period) < first
        points[-1]["partial"] |= (
            _start(next_period(points[-1]["label"], period), period) - DAY > last
        )
    return points


def periods(daily: Daily) -> tuple[list[str], str]:
    """The steps that make a readable line, and the one to begin with."""
    length = (max(daily) - min(daily)).days + 1 if daily else 0
    fit = [
        name
        for name, least, most in (("day", 1, 366), ("week", 21, 1500), ("month", 62, 100_000))
        if least <= length <= most
    ]
    usual = "day" if length <= 31 else "week" if length <= 200 else "month"
    return fit, usual if usual in fit else fit[0] if fit else "day"


def weekdays(daily: Daily) -> list[dict]:
    """What each day of the week brings on average, over the days with sales. Monday is 1."""
    if len(daily) < 14:
        return []
    found = []
    for number in range(1, 8):
        these = [
            value for day, (value, rows) in daily.items() if day.isoweekday() == number and rows
        ]
        found.append(
            {"weekday": number, "value": fmean(these) if these else 0.0, "days": len(these)}
        )
    return found if sum(d["days"] > 0 for d in found) > 1 else []


def abc(values: list[float]) -> dict | None:
    """How many of the goods bring 80 % of the money, the next 15 %, and the rest."""
    sold = sorted((v for v in values if v > 0), reverse=True)
    total = sum(sold)
    if len(sold) < FEW_GOODS or not total:
        return None
    counts, reached = {"a": 0, "b": 0, "c": 0}, 0.0
    for value in sold:
        name = "a" if reached < A_SHARE else "b" if reached < B_SHARE else "c"
        counts[name] += 1
        reached += value / total * 100
    return counts | {"goods": len(sold)}


def movers(now: dict[str, float], before: dict[str, float], most: int = 5) -> dict[str, list]:
    """The goods that brought the most more, and the most less, than in the time before."""
    total = max(sum(now.values()), sum(before.values()), 1e-9)
    changes = []
    for label in now.keys() | before.keys():
        a, b = before.get(label, 0.0), now.get(label, 0.0)
        # Changes too small to matter to the shop, or to the goods themselves.
        if a <= 0 or b <= 0 or abs(b - a) < 0.005 * total or abs(b - a) < 0.1 * a:
            continue
        changes.append({"label": label, "before": a, "value": b, "percent": (b - a) / a * 100})
    changes.sort(key=lambda c: (c["value"] - c["before"], c["label"]))
    return {
        "down": [c for c in changes if c["percent"] < 0][:most],
        "up": [c for c in reversed(changes) if c["percent"] > 0][:most],
    }


def asleep(now: dict[str, float], before: dict[str, float]) -> list[dict]:
    """Goods that were sold before and not at all lately, those that brought the most first."""
    gone = [(value, label) for label, value in before.items() if label not in now and value > 0]
    return [
        {"label": label, "value": value}
        for value, label in sorted(gone, key=lambda g: (-g[0], g[1]))
    ]


def unusual(daily: Daily, most: int = 3) -> list[dict]:
    """Days that brought far more or far less than the same weekday usually does. The last day of
    a file is left out when it is low: it is often not over yet."""
    if len(daily) < 28:
        return []
    last, found = max(daily), []
    for number in range(1, 8):
        these = {d: v for d, (v, rows) in daily.items() if d.isoweekday() == number and rows}
        if len(these) < 4:
            continue
        middle = median(these.values())
        off = median(abs(v - middle) for v in these.values()) * 1.4826
        for day, value in these.items():
            if not middle or abs(value - middle) <= 3.5 * max(off, 0.05 * middle):
                continue
            times = value / middle
            if times >= 1.8 or (times <= 0.4 and day != last):
                found.append({"day": day.isoformat(), "value": value, "usual": middle})
    return sorted(found, key=lambda f: f["day"], reverse=True)[:most]


def forecast(daily: Daily) -> dict | None:
    """The next seven days: each like the average of its last four. How far the same method was
    off in the weeks that are already known says how much to trust it, and gives the range."""
    if not daily:
        return None
    last = max(daily)
    values = {day: value for day, (value, _) in daily.items()}
    weeks = (last - min(daily)).days // 7  # whole weeks before the last day
    tried = min(weeks - FORECAST_WEEKS, 8)
    if tried < 3:
        return None

    def week_after(day: dt.date) -> float:
        return sum(
            fmean(
                values.get(day + n * DAY - 7 * w * DAY, 0.0) for w in range(1, FORECAST_WEEKS + 1)
            )
            for n in range(1, 8)
        )

    errors = []
    for back in range(1, tried + 1):
        until = last - 7 * back * DAY
        real = sum(values.get(until + n * DAY, 0.0) for n in range(1, 8))
        if real > 0:
            errors.append(abs(week_after(until) - real) / real * 100)
    value = week_after(last)
    if len(errors) < 3 or value <= 0 or (error := fmean(errors)) > FORECAST_ERROR:
        return None
    margin = max(error, 5.0) / 100
    return {
        "first": (last + DAY).isoformat(), "last": (last + 7 * DAY).isoformat(), "value": value,
        "low": value * (1 - margin), "high": value * (1 + margin), "error": error,
        "weeks": len(errors),
    }  # fmt: skip


def _start(label: str, period: str) -> dt.date:
    if period == "week":
        return dt.date.fromisocalendar(int(label[:4]), int(label[-2:]), 1)
    if period == "month":
        return dt.date(int(label[:4]), int(label[5:7]), 1)
    return dt.date.fromisoformat(label)
