"""Grouping, frequencies, ratios, ranking, comparisons and filtered rows."""

import math

from dataanalix_engine.analytics.context import Context
from dataanalix_engine.analytics.loading import ROW, Field, parse, period_key
from dataanalix_engine.analytics.results import percent
from dataanalix_engine.analytics.validation import (
    CATEGORY,
    NUMBER,
    NUMERIC_FUNCTIONS,
    PERIODS,
    TIME,
    bad,
    choice,
    column,
    columns,
    kind,
    measure,
    whole,
)

MAX_KEYS, MAX_MEASURES, MAX_ROWS = 3, 8, 200
ADDITIVE = ("count", "sum")  # only these have a meaningful share of a total
# What is told of an average day, by the measure that was asked. The mean of a column is that of one
# row, such as a sale: what a day comes to is the sum.
OF_A_PERIOD = {"count": "count", "unique": "unique", "sum": "sum", "mean": "sum"}
MAX_AVERAGED = 50_000  # groups read to find the averages

Measure = tuple[str, Field | None]


def key_field(context: Context, spec) -> Field:
    """A grouping column, given as `3` or `{"column": 3, "period": "month"}`."""
    if isinstance(spec, dict):
        index = column(context.source, spec.get("column"))
        if spec.get("period") is not None:
            return context.date(index, choice(spec["period"], PERIODS))
    else:
        index = column(context.source, spec)
    return Field(index, CATEGORY)


def measure_field(context: Context, spec) -> Measure:
    function, index = measure(context.source, spec)
    if index is None:
        return function, None
    if function in NUMERIC_FUNCTIONS:
        return function, context.number(index)
    return function, Field(index, CATEGORY)


def as_measure(function: str, field: Field | None) -> tuple:
    return (function, None if field is None else field.name)


def prepare(context: Context, keys: list[Field], measures: list[Measure]):
    fields = keys + [field for _, field in measures if field]
    backend = context.load(fields)
    for field in fields:
        context.require(field)
    return backend


def describe(function: str, field: Field | None) -> dict:
    return {"fn": function, "column": None if field is None else field.column}


def _known(value) -> bool:
    return value is not None and value == value  # not NaN


def averages(
    context: Context, keys: list[Field], measures: list[Measure], most: int,
    order: tuple[int, bool] | None = None,
) -> dict:  # fmt: skip
    """What a day, a week or a month comes to on average, over those that have rows; for each of the
    other categories (`most` of them), if the rows are grouped by any. Nothing without a period.
    An `order` is the place of a measure and whether its highest is first: the categories then come
    by their averages of it, not by name, so that the few that are told are the best ones.
    `averages_count` is how many of them there are in all."""
    dated = [at for at, key in enumerate(keys) if key.period]
    wanted = list(dict.fromkeys((OF_A_PERIOD[f], x) for f, x in measures if f in OF_A_PERIOD))
    if len(dated) != 1 or not wanted:
        return {}
    at, period = dated[0], keys[dated[0]].period
    rows, count = context.backend.group(
        [key.name for key in keys], [as_measure(*m) for m in wanted], None, MAX_AVERAGED + 1
    )
    if count > MAX_AVERAGED:
        return {}
    found: dict[tuple, list[tuple]] = {}
    for row in rows:
        if row[at] is not None:  # a row without a date is in no period
            others = row[:at] + row[at + 1 : len(keys)]
            found.setdefault(others, []).append(row[len(keys) :])
    first = None  # the measure that the categories are put in order by
    if order and len(keys) > 1 and measures[order[0]][0] in OF_A_PERIOD:
        function, field = measures[order[0]]
        first = describe(OF_A_PERIOD[function], field)
    told = []
    for others in sorted(found, key=lambda key: [(k is None, k or "") for k in key]):
        of_these = []
        for (function, field), values in zip(wanted, zip(*found[others], strict=True), strict=True):
            if known := [float(value) for value in values if _known(value)]:
                of_these.append(
                    ({"key": list(others)} if others else {})
                    | {"per": period, **describe(function, field)}
                    | {"periods": len(known), "average": math.fsum(known) / len(known)}
                )
        if of_these:
            told.append(of_these)
    if not told:
        return {}
    if first:

        def place(of_these: list[dict]) -> tuple[bool, float]:
            own = [item["average"] for item in of_these if first.items() <= item.items()]
            return (not own, (-own[0] if order[1] else own[0]) if own else 0)

        told.sort(key=place)
    return {
        "averages": [item for of_these in told[:most] for item in of_these],
        **({"averages_order": "desc" if order[1] else "asc"} if first else {}),
        **({"averages_count": len(told)} if len(keys) > 1 else {}),
    }


def aggregate(context: Context, params: dict) -> dict:
    group_by = params.get("group_by", [])
    wanted = params.get("measures")
    if not isinstance(group_by, list) or len(group_by) > MAX_KEYS:
        raise bad()
    if not isinstance(wanted, list) or not 1 <= len(wanted) <= MAX_MEASURES:
        raise bad()
    keys = [key_field(context, spec) for spec in group_by]
    measures = [measure_field(context, spec) for spec in wanted]
    limit = whole(params.get("limit", 100), 1, context.limits.groups)
    sort_by = params.get("sort_by")
    order = by_average = None
    if sort_by is not None:
        at = whole(sort_by, 0, len(measures) - 1)
        by_average = (at, choice(params.get("order", "desc"), ("asc", "desc")) == "desc")
        order = (len(keys) + at, by_average[1])

    backend = prepare(context, keys, measures)
    asked = [as_measure(*m) for m in measures]
    totals = backend.group([], asked)[0][0]
    context.check_precision(*(t for t, m in zip(totals, measures, strict=True) if m[0] == "sum"))

    groups, count = [], 0
    if keys:
        rows, count = backend.group([k.name for k in keys], asked, order, limit)
        for row in rows:
            labels, found = row[: len(keys)], row[len(keys) :]
            groups.append(
                {
                    "key": list(labels),
                    "values": list(found),
                    "shares": [
                        percent(value, total) if function in ADDITIVE and _known(value) else None
                        for value, total, (function, _) in zip(found, totals, measures, strict=True)
                    ],
                }
            )
        for at, key in enumerate(keys):
            if not key.period:
                context.similar(key.column, [g["key"][at] for g in groups])
        if count > len(groups):
            context.warn("result_truncated", count=count - len(groups))
    mean_of = averages(context, keys, measures, limit, by_average)
    for key in keys:
        if mean_of and key.period and key.period != "day":
            context.warn("edge_periods_may_be_partial", key.column)
    return {
        "group_by": [{"column": k.column, "period": k.period} for k in keys],
        "measures": [describe(*m) for m in measures],
        "totals": list(totals),
        **mean_of,
        "group_count": count,
        "groups": groups,
    }


def frequency(context: Context, params: dict) -> dict:
    index = column(context.source, params.get("column"))
    limit = whole(params.get("limit", 20), 1, context.limits.groups)
    field = Field(index, CATEGORY)
    backend = context.load([field])
    context.require(field)
    counts = context.loaded.counts[field.name]
    # One more than asked: the group of missing cells is not a value and is left out.
    rows, groups = backend.group([field.name], [("rows", None)], (1, True), limit + 1)
    listed = [(value, n) for value, n in rows if value is not None][:limit]
    context.similar(index, [value for value, _ in listed])
    return {
        "column": index,
        "distinct": groups - (1 if counts.missing else 0),
        "counted": counts.filled,
        "values": [
            {"value": v, "count": n, "percent": percent(n, counts.filled)} for v, n in listed
        ],
        "other_count": counts.filled - sum(n for _, n in listed),
    }


def ratio(context: Context, params: dict) -> dict:
    """One measure divided by another, overall and per group. Of a list of keys a group has a list
    of labels, as in `aggregate`; of one that stands alone, its label. The groups come by their
    names, or by the ratio when an `order` is asked for: then the best ones are not cut off."""
    over = measure_field(context, params.get("numerator"))
    under = measure_field(context, params.get("denominator"))
    group_by = params.get("group_by")
    several = isinstance(group_by, list)
    if several and len(group_by) > MAX_KEYS:
        raise bad()
    specs = group_by if several else [] if group_by is None else [group_by]
    keys = [key_field(context, spec) for spec in specs]
    limit = whole(params.get("limit", 100), 1, context.limits.groups)
    order = params.get("order")
    descending = order is not None and choice(order, ("asc", "desc")) == "desc"
    backend = prepare(context, keys, [over, under])
    asked = [as_measure(*over), as_measure(*under)]
    zero = 0

    def divide(a, b):
        nonlocal zero
        if not (_known(a) and _known(b)):
            return None
        if b == 0:
            zero += 1
            return None
        return float(a) / float(b)

    top, bottom = backend.group([], asked)[0][0]
    overall = {"numerator": top, "denominator": bottom, "ratio": divide(top, bottom)}
    groups, count = [], 0
    if keys:
        found, count = backend.group([k.name for k in keys], asked, None, None if order else limit)
        for *labels, a, b in found:
            told = {"numerator": a, "denominator": b, "ratio": divide(a, b)}
            groups.append({"key": labels if several else labels[0]} | told)
        if order:
            unknown = [g for g in groups if g["ratio"] is None]
            known = [g for g in groups if g["ratio"] is not None]
            known.sort(key=lambda g: -g["ratio"] if descending else g["ratio"])
            groups = [*known, *unknown][:limit]
        for at, key in enumerate(keys):
            if not key.period:
                labels = [g["key"][at] if several else g["key"] for g in groups]
                context.similar(key.column, labels)
        if count > len(groups):
            context.warn("result_truncated", count=count - len(groups))
    if zero:
        context.warn("division_by_zero", count=zero)
    return {
        "numerator": describe(*over),
        "denominator": describe(*under),
        "group_by": [{"column": k.column, "period": k.period} for k in keys],
        "overall": overall,
        "group_count": count,
        "groups": groups,
    }


def ranking(context: Context, params: dict) -> dict:
    """The best and worst categories by one measure."""
    index = column(context.source, params.get("category"))
    chosen = measure_field(context, params.get("measure"))
    n = whole(params.get("n", 5), 1, 50)
    key = Field(index, CATEGORY)
    backend = prepare(context, [key], [chosen])
    asked = [as_measure(*chosen)]
    total = backend.group([], asked)[0][0][0]
    additive = chosen[0] in ADDITIVE

    def side(descending: bool) -> list[dict]:
        # One more than asked, for the group of rows that have no category.
        rows, _ = backend.group([key.name], asked, (1, descending), n + 1)
        listed = [(k, v) for k, v in rows if k is not None and _known(v)][:n]
        return [
            {"value": k, "result": v, "share": percent(v, total) if additive else None}
            for k, v in listed
        ]

    _, groups = backend.group([key.name], asked, None, 1)
    categories = groups - (1 if context.loaded.counts[key.name].missing else 0)
    if categories < 2 * n:
        context.warn("top_bottom_overlap", index, categories)
    top, bottom = side(True), side(False)
    context.similar(index, list({item["value"] for item in top + bottom}))
    return {
        "category": index,
        "measure": describe(*chosen),
        "categories": categories,
        "total": total,
        "top": top,
        "bottom": bottom,
    }


def compare(context: Context, params: dict) -> dict:
    """The same measure for two categories, or for two periods of a date column."""
    index = column(context.source, params.get("column"))
    period = params.get("period")
    wanted = [params.get("first"), params.get("second")]
    if not all(isinstance(w, str) and w.strip() and len(w) <= 500 for w in wanted):
        raise bad()
    chosen = measure_field(context, params.get("measure"))
    if period is None:
        key = Field(index, CATEGORY)
    else:
        key = context.date(index, choice(period, PERIODS))
        # A date inside the period is accepted too: "2026-02-10" means February by month.
        wanted = [
            period_key(moment, period) if (moment := parse(w.strip(), TIME, False)) else w.strip()
            for w in wanted
        ]
    backend = prepare(context, [key], [chosen])
    rows, _ = backend.group([key.name], [as_measure(*chosen), ("rows", None)])
    found = {k: (v, n) for k, v, n in rows}
    sides = []
    for value in wanted:
        result, count = found.get(value, (None, 0))
        if not count:
            context.warn("no_matching_rows", index)
        sides.append({"value": value, "result": result, "rows": count})
    a, b = (s["result"] for s in sides)
    both = _known(a) and _known(b)
    change = float(b) - float(a) if both else None
    if both and a == 0:
        context.warn("division_by_zero", count=1)
    return {
        "column": index,
        "period": period,
        "measure": describe(*chosen),
        "first": sides[0],
        "second": sides[1],
        "difference": change,
        "percent_change": percent(change, abs(float(a))) if both else None,
        "ratio": float(b) / float(a) if both and a != 0 else None,
    }


def rows(context: Context, params: dict) -> dict:
    """Filtered rows, sorted by the columns' own types."""
    chosen = columns(context.source, params.get("columns"), most=50)
    sort = params.get("sort", [])
    if not isinstance(sort, list) or len(sort) > MAX_KEYS:
        raise bad()
    limit = whole(params.get("limit", 50), 1, MAX_ROWS)
    shown = [Field(index, CATEGORY) for index in chosen]
    by = []
    for spec in sort:
        if not isinstance(spec, dict):
            raise bad()
        index = column(context.source, spec.get("column"))
        what = kind(context.source, index)
        down = choice(spec.get("order", "asc"), ("asc", "desc")) == "desc"
        by.append((Field(index, what if what in (NUMBER, TIME) else CATEGORY), down))
    backend = context.load(shown + [field for field, _ in by])
    found = backend.select(
        [ROW, *(f.name for f in shown)], [(f.name, down) for f, down in by], limit
    )
    return {
        "columns": chosen,
        "matched": context.loaded.rows,
        "rows": [{"row": int(row[0]), "values": list(row[1:])} for row in found],
    }
