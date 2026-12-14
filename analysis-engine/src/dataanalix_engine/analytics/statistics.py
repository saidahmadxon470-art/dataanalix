"""Descriptive statistics, distributions and relations between columns.

Conventions: variance and standard deviation are of a sample (divided by n - 1); quantiles
interpolate linearly; skewness is the adjusted Fisher-Pearson coefficient. Missing and
unreadable cells are left out and counted.
"""

import math

from dataanalix_engine.analytics.context import Context
from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.analytics.loading import Field
from dataanalix_engine.analytics.results import percent
from dataanalix_engine.analytics.validation import (
    CATEGORY,
    NUMBER,
    NUMERIC_FUNCTIONS,
    TIME,
    choice,
    column,
    columns,
    kind,
    whole,
)

MAX_CATEGORIES = 50
QUANTILES = (0.05, 0.25, 0.5, 0.75, 0.95)


def summary(context: Context, params: dict) -> dict:
    chosen = columns(context.source, params.get("columns"))
    fields = []
    for index in chosen:
        what = kind(context.source, index)
        fields.append(Field(index, CATEGORY))
        if what != CATEGORY:
            fields.append(Field(index, what))
        elif context.source.columns[index].type == "text":
            fields += [Field(index, NUMBER), Field(index, TIME)]  # it may mostly be either
    backend = context.load(fields)

    described = []
    for index in chosen:
        what = kind(context.source, index)
        if context.source.columns[index].type == "text":
            for guess in (NUMBER, TIME):
                maybe = Field(index, guess)
                if context.loaded.counts[maybe.name].filled and context.readable(maybe):
                    what = guess
                    break
        field = Field(index, what)
        context.require(field)
        counts = context.loaded.counts[field.name]
        item = {
            "column": index,
            "kind": what,
            "count": counts.filled,
            "missing": counts.missing,
            "invalid": counts.invalid,
        }
        name = field.name
        if what == NUMBER:
            names = ("unique", *NUMERIC_FUNCTIONS)
            asked = [(f, name) for f in names]
            asked += [("quantile", name, 0.25), ("quantile", name, 0.75)]
            found = backend.group([], asked)[0][0]
            item |= dict(zip((*names, "q1", "q3"), found, strict=True))
            context.check_precision(item["sum"], item["min"], item["max"])
            if counts.filled == 1:
                context.warn("small_sample", index, 1)
        elif what == TIME:
            unique, low, high = backend.group([], [("unique", name), ("min", name), ("max", name)])[
                0
            ][0]
            item |= {"unique": unique, "min": low, "max": high}
        else:
            item["unique"] = backend.group([], [("unique", name)])[0][0][0]
            rows, _ = backend.group([name], [("rows", None)], (1, True), 2)
            top = next(((v, n) for v, n in rows if v is not None), (None, 0))
            item |= {"top": top[0], "top_count": top[1]}
        described.append(item)
    return {"columns": described}


def distribution(context: Context, params: dict) -> dict:
    index = column(context.source, params.get("column"))
    bins = params.get("bins")
    if bins is not None:
        bins = whole(bins, 2, 50)
    field = context.number(index)
    backend = context.load([field])
    context.require(field)
    name = field.name
    asked = [(f, name) for f in ("count", "min", "max", "mean", "std_dev", "skewness")]
    asked += [("quantile", name, q) for q in QUANTILES]
    count, low, high, mean, std, skew, *found = backend.group([], asked)[0][0]

    histogram = []
    if count:
        if bins is None:
            bins = min(50, math.ceil(math.log2(count)) + 1)  # Sturges' rule
        if low == high:
            histogram = [{"from": low, "to": high, "count": count}]
        else:
            width = (float(high) - float(low)) / bins
            if not math.isfinite(width) or width <= 0:
                raise AnalyticsError("analysis_wrong_type", index)
            histogram = [
                {
                    "from": float(low) + i * width,
                    "to": float(high) if i == bins - 1 else float(low) + (i + 1) * width,
                    "count": n,
                }
                for i, n in enumerate(backend.histogram(name, float(low), width, bins))
            ]
    if count < 3:
        skew = None
        context.warn("small_sample", index, count)
    elif low == high:
        skew = None
        context.warn("no_spread", index)
    return {
        "column": index,
        "count": count,
        "min": low,
        "max": high,
        "mean": mean,
        "std_dev": std,
        "skewness": skew,
        "quantiles": [{"q": q, "value": v} for q, v in zip(QUANTILES, found, strict=True)],
        "histogram": histogram,
    }


def correlation(context: Context, params: dict) -> dict:
    chosen = columns(context.source, params.get("columns"), least=2)
    method = choice(params.get("method", "pearson"), ("pearson", "spearman"))
    fields = [context.number(index) for index in chosen]
    backend = context.load(fields)
    for field in fields:
        context.require(field)
    pairs, undefined = [], 0
    for i, first in enumerate(fields):
        for second in fields[i + 1 :]:
            r, n = backend.correlation(first.name, second.name, method)
            undefined += r is None or r != r
            pairs.append({"a": first.column, "b": second.column, "r": r, "n": n})
    if undefined:
        context.warn("correlation_undefined", count=undefined)
    context.warn("correlation_not_causation")
    return {"method": method, "columns": chosen, "pairs": pairs}


def crosstab(context: Context, params: dict) -> dict:
    """How two categories go together, with Cramér's V for how strongly (0 to 1)."""
    first = column(context.source, params.get("rows"))
    second = column(context.source, params.get("columns"))
    if first == second:
        raise AnalyticsError("analysis_bad_parameter", first)
    a, b = Field(first, CATEGORY), Field(second, CATEGORY)
    backend = context.load([a, b])
    context.require(a)
    context.require(b)
    for field in (a, b):
        if backend.group([], [("unique", field.name)])[0][0][0] > MAX_CATEGORIES:
            raise AnalyticsError("analysis_too_many_groups", field.column)
    rows, _ = backend.group([a.name, b.name], [("rows", None)])
    cells = {(x, y): n for x, y, n in rows if x is not None and y is not None}
    across = sorted({x for x, _ in cells})
    down = sorted({y for _, y in cells})
    row_totals = [sum(cells.get((x, y), 0) for y in down) for x in across]
    column_totals = [sum(cells.get((x, y), 0) for x in across) for y in down]
    total = sum(row_totals)

    strength = None
    if total and len(across) > 1 and len(down) > 1:
        chi = 0.0
        for x, row_total in zip(across, row_totals, strict=True):
            for y, column_total in zip(down, column_totals, strict=True):
                expected = row_total * column_total / total
                chi += (cells.get((x, y), 0) - expected) ** 2 / expected
        strength = math.sqrt(chi / (total * (min(len(across), len(down)) - 1)))
        if min(row_totals) * min(column_totals) / total < 5:
            context.warn("small_expected_counts")
    context.similar(first, across)
    context.similar(second, down)
    counts = [[cells.get((x, y), 0) for y in down] for x in across]
    return {
        "rows": first,
        "columns": second,
        "row_values": across,
        "column_values": down,
        "counts": counts,
        "row_percent": [
            [percent(n, t) for n in line] for line, t in zip(counts, row_totals, strict=True)
        ],
        "total": total,
        "cramers_v": strength,
    }
