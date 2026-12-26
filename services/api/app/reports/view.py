"""The part of a stored result a report shows, in one plain shape per kind of result.

The engine's results are the source of truth and are never recalculated here: this only picks
fields, names the columns, and cuts long lists to what a document can hold (the cut is recorded
so the report can say so). Rows of a dataset never pass through here: `rows` is not supported.
"""

import datetime as dt
from itertools import pairwise
from typing import Any

from app.reports.change import whole

SUPPORTED = (
    "summary", "frequency", "aggregate", "ranking", "compare", "trend", "correlation",
    "distribution",
)  # fmt: skip

MAX_GROUPS = 50
MAX_POINTS = 400
MAX_FREQUENCY = 30
MAX_BINS = 30
MAX_LABEL = 80
# A shop that opens on two days of a week still has days close to each other. A file with one
# row for each week or month has none.
CLOSE_DAYS = 3

_STATS = (
    "count",
    "missing",
    "invalid",
    "unique",
    "sum",
    "mean",
    "median",
    "min",
    "max",
    "q1",
    "q3",
)


def label(value: Any) -> str | None:
    """A category or period as text. A missing category stays None: it is shown as such."""
    if value is None:
        return None
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    return text[:MAX_LABEL]


def _names(columns: list[dict]) -> dict[int, str]:
    return {column["index"]: str(column["name"])[:MAX_LABEL] for column in columns}


def _measure(measure: dict, names: dict[int, str]) -> dict:
    column = measure.get("column")
    return {"fn": measure["fn"], "column": names.get(column) if column is not None else None}


def normalize(operation: str, data: dict, columns: list[dict]) -> dict:
    names = _names(columns)
    match operation:
        case "summary":
            return {
                "kind": "stats",
                "columns": [
                    {"name": names.get(c["column"], "?"), "type": c["kind"]}
                    | {key: c[key] for key in _STATS if key in c}
                    for c in data["columns"]
                ],
            }
        case "trend":
            series = data["series"]
            return {
                "kind": "series",
                "period": data["period"],
                "measure": _measure(data["measure"], names),
                "column": names.get(data["column"], "?"),
                "first": data.get("first_date"),
                "last": data.get("last_date"),
                "total_points": len(series),
                "points": [
                    {
                        "label": label(p["period"]),
                        "value": p["result"],
                        "rows": p["rows"],
                        "percent_change": p["percent_change"],
                    }
                    for p in series[:MAX_POINTS]
                ],
            }
        case "ranking":

            def pick(items):
                return [
                    {"label": label(i["value"]), "value": i["result"], "share": i["share"]}
                    for i in items
                ]

            return {
                "kind": "ranking",
                "category": names.get(data["category"], "?"),
                "measure": _measure(data["measure"], names),
                "categories": data["categories"],
                "total": data["total"],
                "top": pick(data["top"]),
                "bottom": pick(data["bottom"]),
            }
        case "aggregate":
            groups = data["groups"]
            return {
                "kind": "groups",
                "group_by": [names.get(g["column"], "?") for g in data["group_by"]],
                "periods": [g.get("period") for g in data["group_by"]],
                "measures": [_measure(m, names) for m in data["measures"]],
                "totals": data["totals"],
                "group_count": data["group_count"],
                "rows": [
                    {
                        "key": [label(k) for k in g["key"]],
                        "values": g["values"],
                        "shares": g["shares"],
                    }
                    for g in groups[:MAX_GROUPS]
                ],
            }
        case "compare":
            return {
                "kind": "comparison",
                "column": names.get(data["column"], "?"),
                "period": data.get("period"),
                "measure": _measure(data["measure"], names),
                "first": {
                    "label": label(data["first"]["value"]),
                    "value": data["first"]["result"],
                    "rows": data["first"]["rows"],
                },
                "second": {
                    "label": label(data["second"]["value"]),
                    "value": data["second"]["result"],
                    "rows": data["second"]["rows"],
                },
                "difference": data["difference"],
                "percent_change": data["percent_change"],
                "ratio": data["ratio"],
            }
        case "frequency":
            return {
                "kind": "frequency",
                "column": names.get(data["column"], "?"),
                "distinct": data["distinct"],
                "counted": data["counted"],
                "other_count": data["other_count"],
                "values": [
                    {"label": label(v["value"]), "count": v["count"], "percent": v["percent"]}
                    for v in data["values"][:MAX_FREQUENCY]
                ],
            }
        case "distribution":
            return {
                "kind": "distribution",
                "column": names.get(data["column"], "?"),
                "count": data["count"],
                "min": data["min"],
                "max": data["max"],
                "mean": data["mean"],
                "std_dev": data["std_dev"],
                "skewness": data["skewness"],
                "quantiles": data["quantiles"],
                "histogram": data["histogram"][:MAX_BINS],
            }
        case "correlation":
            return {
                "kind": "correlation",
                "method": data["method"],
                "pairs": [
                    {
                        "a": names.get(p["a"], "?"),
                        "b": names.get(p["b"], "?"),
                        "r": p["r"],
                        "n": p["n"],
                    }
                    for p in data["pairs"][:MAX_GROUPS]
                ],
            }
        case "profile":
            return {
                "kind": "quality",
                "rows": data["rows"],
                "duplicate_rows": data["duplicate_rows"],
                "duplicate_percent": data["duplicate_percent"],
            }
    raise ValueError(f"unsupported operation: {operation}")


def changes(trend: dict) -> list[float | None]:
    """The change of each period against the one before it, as a percentage. None beside a period
    that the file covers only in part: a half of a week is always less than a week."""
    points, full = trend["points"], {point["label"] for point in whole(trend)}
    known = [point["label"] in full for point in points]
    return [
        point["percent_change"] if known[at] and at and known[at - 1] else None
        for at, point in enumerate(points)
    ]


def lowest(ranking: dict) -> list[dict]:
    """The names at the end of a ranking that are not among the first ones already."""
    first = {item["label"] for item in ranking["top"]}
    return [item for item in ranking["bottom"] if item["label"] not in first]


def before(data: dict, days: tuple[dt.date, dt.date], now: dict) -> dict:
    """What the time before brought, beside what the report is about."""
    [then] = data["columns"]
    value, brought = then.get("sum"), now.get("sum")
    known = value is not None and value > 0 and brought is not None
    return {
        "kind": "before",
        "first": days[0].isoformat(),
        "last": days[1].isoformat(),
        "value": value,
        "rows": then.get("count"),
        "now": brought,
        "now_rows": now.get("count"),
        "percent": (brought - value) / value * 100 if known else None,
    }


def average_day(data: dict, columns: list[dict]) -> dict | None:
    """What a day comes to, from rows grouped by the day. None if the file does not tell days: the
    average of twelve monthly totals is not what a day brings."""
    days = sorted(dt.date.fromisoformat(g["key"][0]) for g in data["groups"] if g["key"][0])
    close = sum((after - before).days <= CLOSE_DAYS for before, after in pairwise(days))
    if not data.get("averages") or not close or close * 3 < len(days) - 1:
        return None
    [found, *_] = data["averages"]
    return {
        "kind": "average_day",
        "measure": _measure(found, _names(columns)),
        "average": found["average"],
        "days": found["periods"],
    }


def used_columns(columns: list[dict]) -> list[str]:
    return [str(c["name"])[:MAX_LABEL] for c in columns]
