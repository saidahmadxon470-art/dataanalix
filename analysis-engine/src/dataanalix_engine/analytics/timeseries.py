"""A measure over calendar periods, with the change from each period to the next."""

import datetime as dt

from dataanalix_engine.analytics.aggregation import (
    as_measure,
    averages,
    describe,
    measure_field,
)
from dataanalix_engine.analytics.context import Context
from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.analytics.loading import Field, period_key
from dataanalix_engine.analytics.results import percent
from dataanalix_engine.analytics.validation import PERIODS, TIME, choice, column

MAX_PERIODS = 2000


def next_period(key: str, period: str) -> str:
    year = int(key[:4])
    if period == "year":
        return f"{year + 1:04d}"
    if period == "quarter":
        quarter = int(key[-1])
        return f"{year + quarter // 4:04d}-Q{quarter % 4 + 1}"
    if period == "month":
        month = int(key[5:7])
        return f"{year + month // 12:04d}-{month % 12 + 1:02d}"
    if period == "day":
        return (dt.date.fromisoformat(key) + dt.timedelta(days=1)).isoformat()
    monday = dt.date.fromisocalendar(year, int(key[-2:]), 1) + dt.timedelta(weeks=1)
    return period_key(monday.isoformat(), "week")


def trend(context: Context, params: dict) -> dict:
    """Every period from the first to the last, including those with no rows."""
    index = column(context.source, params.get("column"))
    period = choice(params.get("period", "month"), PERIODS)
    chosen = measure_field(context, params.get("measure", {"fn": "count"}))
    key = context.date(index, period)
    moment = Field(index, TIME)
    backend = context.load([key, moment] + ([chosen[1]] if chosen[1] else []))
    context.require(key)
    if chosen[1]:
        context.require(chosen[1])

    rows, groups = backend.group(
        [key.name], [as_measure(*chosen), ("rows", None)], None, MAX_PERIODS + 1
    )
    if groups > MAX_PERIODS + 1:
        raise AnalyticsError("analysis_too_many_groups", index)
    found = {k: (v, n) for k, v, n in rows if k is not None}
    first_day, last_day = backend.group([], [("min", moment.name), ("max", moment.name)])[0][0]

    # Counts and sums of a period with no rows are zero; a mean of nothing is unknown.
    nothing = 0 if chosen[0] in ("count", "sum", "unique") else None
    series, previous, empty = [], None, 0
    at, last = min(found, default=None), max(found, default=None)
    while at is not None:
        value, count = found.get(at, (nothing, 0))
        known = value is not None and value == value
        usable = known and previous is not None
        empty += not count
        change = float(value) - float(previous) if usable else None
        series.append(
            {
                "period": at,
                "result": value,
                "rows": count,
                "change": change,
                "percent_change": percent(change, abs(float(previous))) if usable else None,
            }
        )
        previous = value if known else None
        if at == last:
            break
        if len(series) >= MAX_PERIODS:
            raise AnalyticsError("analysis_too_many_groups", index)
        at = next_period(at, period)

    if empty:
        context.warn("periods_without_rows", index, empty)
    if period != "day" and len(series) > 1:
        context.warn("edge_periods_may_be_partial", index)
    return {
        "column": index,
        "period": period,
        "measure": describe(*chosen),
        "first_date": None if first_day is None else first_day[:10],
        "last_date": None if last_day is None else last_day[:10],
        **averages(context, [key], [chosen], 1),
        "series": series,
    }
