"""Results shaped for drawing: series over categories, points and box plots.

They are calculations like the others; nothing here knows what a chart looks like.
"""

from dataanalix_engine.analytics.aggregation import (
    ADDITIVE,
    as_measure,
    describe,
    key_field,
    measure_field,
    prepare,
)
from dataanalix_engine.analytics.context import Context
from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.analytics.loading import ROW, Field
from dataanalix_engine.analytics.timeseries import next_period
from dataanalix_engine.analytics.validation import (
    CATEGORY,
    NUMBER,
    bad,
    choice,
    column,
    kind,
    whole,
)

MAX_SERIES = 8  # as many as can be told apart
MAX_CATEGORIES = 1000
MAX_WITH_SERIES = 5000  # categories read before the largest are picked
MAX_POINTS = 5000
MAX_BOXES = 30
BOX_EXAMPLES = 30
WHISKER = 1.5  # Tukey's box plot: whiskers reach the furthest value within 1.5 x IQR


def _known(value) -> bool:
    return value is not None and value == value  # not NaN


def series(context: Context, params: dict) -> dict:
    """One measure per category, optionally split into series.

    `order` "value" keeps the largest categories and can add up the rest (counts and sums);
    "category" runs them in their natural order, filling empty periods, and drops none.
    """
    x = key_field(context, params.get("x"))
    time_like = x.period is not None
    if not time_like and context.source.columns[x.column].type in ("date", "datetime"):
        raise bad("analysis_wrong_type", x.column)  # a date axis needs a period
    chosen = measure_field(context, params.get("measure", {"fn": "count"}))
    order = choice(params.get("order", "value"), ("value", "category"))
    limit = whole(params.get("limit", 20), 1, MAX_CATEGORIES)
    split = params.get("split")
    keys = [x]
    if split is not None:
        index = column(context.source, split)
        if index == x.column:
            raise bad("analysis_bad_parameter", index)
        keys.append(Field(index, CATEGORY))

    backend = prepare(context, keys, [chosen])
    asked = [as_measure(*chosen)]
    function = chosen[0]
    additive = function in ADDITIVE
    total = backend.group([], asked)[0][0][0]
    context.check_precision(total if function == "sum" else None)

    minimum = None  # parts of a whole cannot be negative
    if function == "sum":
        minimum = backend.group([], [("min", chosen[1].name)])[0][0][0]

    split_names: list = []
    if split is not None:
        rows, count = backend.group([keys[1].name], asked, None, MAX_SERIES + 1)
        if count > MAX_SERIES:
            raise AnalyticsError("analysis_too_many_groups", keys[1].column)
        split_names = [row[0] for row in rows]
        context.similar(keys[1].column, split_names)

    numeric = not time_like and kind(context.source, x.column) == NUMBER
    # Numbers and periods cannot be left out of the middle of an axis, nor dropped silently.
    every = order == "category" and (time_like or numeric)
    sort = (1, True) if order == "value" else None
    rows, distinct = backend.group([x.name], asked, sort, limit + 1)
    # A missing date or number has no place on an axis; a missing category is a category.
    if every:
        missing = 1 if context.loaded.counts[x.name].missing else 0
        missing += 1 if context.loaded.counts[x.name].invalid and not missing else 0
        if distinct - missing > limit:
            raise AnalyticsError("analysis_too_many_groups", x.column)
        rows = [row for row in rows if row[0] is not None]
        if numeric:
            rows.sort(key=lambda row: float(row[0].replace(",", ".")))
    categories = [row[0] for row in rows[:limit]]
    values = {row[0]: row[1] for row in rows[:limit]}

    if time_like and order == "category" and categories:
        filled, at = [], categories[0]
        while True:
            filled.append(at)
            if at == categories[-1]:
                break
            if len(filled) >= limit:
                raise AnalyticsError("analysis_too_many_groups", x.column)
            at = next_period(at, x.period)
        if len(filled) > len(categories):
            context.warn("periods_without_rows", x.column, len(filled) - len(categories))
        categories = filled

    # A count or sum over nothing is zero; a mean of nothing is unknown.
    nothing = 0 if additive else None
    other = None
    total_categories = distinct if not every else len(categories)
    if not every and distinct > len(categories):
        context.warn("result_truncated", x.column, distinct - len(categories))
        if additive and split is None and _known(total):
            shown = sum(v for v in values.values() if _known(v))
            other = float(total) - float(shown)

    if split is None:
        found = [{"name": None, "values": [values.get(c, nothing) for c in categories]}]
    else:
        if distinct > MAX_WITH_SERIES:
            raise AnalyticsError("analysis_too_many_groups", x.column)
        rows, _ = backend.group([x.name, keys[1].name], asked)
        cells = {(a, b): v for a, b, v in rows}
        found = [
            {"name": name, "values": [cells.get((c, name), nothing) for c in categories]}
            for name in split_names
            # A series with no row on this axis (all its dates missing, say) is not one.
            if any((c, name) in cells for c in categories)
        ]
    if not time_like:
        context.similar(x.column, categories)
    return {
        "x": {"column": x.column, "period": x.period},
        "split": None if split is None else keys[1].column,
        "measure": describe(*chosen),
        "categories": categories,
        "series": found,
        "total_categories": total_categories,
        "other": other,
        "total": total,
        "minimum": minimum,
    }


def points(context: Context, params: dict) -> dict:
    """Pairs of numbers, one per row. A large table is thinned evenly, keeping the extremes."""
    first = column(context.source, params.get("x"))
    second = column(context.source, params.get("y"))
    limit = whole(params.get("limit", 2000), 10, MAX_POINTS)
    split = params.get("split")
    x, y = context.number(first), context.number(second)
    group = None if split is None else Field(column(context.source, split), CATEGORY)
    backend = context.load([x, y] + ([group] if group else []))
    for field in (x, y):
        context.require(field)
    if group:
        context.require(group)

    fields = [ROW, x.name, y.name] + ([group.name] if group else [])
    pairs, rows = backend.sample(fields, [x.name, y.name], limit)
    if pairs > len(rows):
        context.warn("points_sampled", count=pairs - len(rows))
    return {
        "x": x.column,
        "y": y.column,
        "split": None if group is None else group.column,
        "total": pairs,
        "points": [
            {
                "row": int(row[0]),
                "x": row[1],
                "y": row[2],
                "group": row[3] if group else None,
            }
            for row in rows
        ],
    }


def boxplot(context: Context, params: dict) -> dict:
    """Quartiles, whiskers and the values beyond them, overall or per category."""
    index = column(context.source, params.get("column"))
    by = params.get("by")
    value = context.number(index)
    group = None if by is None else Field(column(context.source, by), CATEGORY)
    if group and group.column == index:
        raise bad("analysis_bad_parameter", index)
    backend = context.load([value] + ([group] if group else []))
    context.require(value)
    if group:
        context.require(group)

    name = value.name
    asked = [
        ("count", name),
        ("min", name),
        ("quantile", name, 0.25),
        ("median", name),
        ("quantile", name, 0.75),
        ("max", name),
    ]
    if group is None:
        rows = [(None, *backend.group([], asked)[0][0])]
        groups = 1
    else:
        # The largest groups, if there are too many to read side by side.
        rows, groups = backend.group([group.name], asked, (1, True), MAX_BOXES)
        if groups > len(rows):
            context.warn("result_truncated", group.column, groups - len(rows))
        rows = sorted(rows, key=lambda row: (row[0] is None, row[0] or ""))
        context.similar(group.column, [row[0] for row in rows])

    boxes = []
    for key, count, low, q1, median, q3, high in rows:
        if not count:
            continue
        reach = WHISKER * (float(q3) - float(q1))
        start, end, beyond, examples = backend.whiskers(
            name,
            None if group is None else group.name,
            key,
            float(q1) - reach,
            float(q3) + reach,
            BOX_EXAMPLES,
        )
        boxes.append(
            {
                "group": key,
                "count": count,
                "min": low,
                "q1": q1,
                "median": median,
                "q3": q3,
                "max": high,
                "whisker_low": start,
                "whisker_high": end,
                "outliers": beyond,
                "examples": [{"row": int(row), "value": v} for row, v in examples],
            }
        )
    return {"column": index, "by": None if group is None else group.column, "boxes": boxes}
