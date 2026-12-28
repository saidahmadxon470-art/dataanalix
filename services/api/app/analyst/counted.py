"""What a step counts, told beside its number: what is added up, which rows are taken, and what is
taken whole.

Asked for telephones sold on credit, a model planned everything that was sold on credit, and wrote
"telephones" above the sum. The arithmetic was right, so no check could see it. What is told here
is read from the request that goes to the engine, never from the words of the model, and what has
no condition is named: "goods: all".
"""

import datetime as dt
import math
from typing import Any

from dataanalix_engine.analytics.loading import ORDERED, period_key
from dataanalix_engine.analytics.validation import CATEGORY, KINDS, NUMBER, TIME
from dataanalix_engine.values import date_key, number_key

from app.analyst.context import clean
from app.dashboard.columns import names_receipt
from app.reports import detect

LISTED = 5  # values of one condition that are written out; the rest are counted
MOST = 8  # columns that are told to be taken whole
_WHOLE_ROWS = {"operation": "duplicates"}
# What a question can ask for. Charts have operations of their own, told by the chart itself.
_ASKED = {
    "summary", "frequency", "aggregate", "ratio", "ranking", "compare", "trend", "distribution",
    "correlation", "rows",
}  # fmt: skip
_NOT_A_NUMBER = {None, math.inf, -math.inf}  # 1e400 is more than a number can hold
_NEEDS_A_NUMBER = {"sum", "per", "mean", "median", "min", "max", "variance", "std_dev"}
_LEFT_OUT = {"missing_excluded", "invalid_excluded"}  # warnings of the engine


def _kind(column: dict, op: str, values: list[str]) -> str:
    """What the engine compares. A word is looked for in the cell as it is written."""
    if not values or op == "contains":
        return CATEGORY
    kind = KINDS[column["type"]]
    if kind == CATEGORY and op in ORDERED:
        return TIME if number_key(values[0], True) is None else NUMBER
    return kind


def _days(op: str, values: list[str], moments: list[str]) -> list[tuple[str, list[str]]]:
    """The same condition, told by the days that it takes in: "before 1 November" is up to 31
    October. A value with a time in it stays a moment."""
    whole = all(":" not in value for value in values)
    told = [m[:10] if ":" not in v else m for v, m in zip(values, moments, strict=True)]
    if op == "between" and (not whole or told[0] > told[1]):
        return [("gte", told[:1]), ("lte", told[1:])]
    if op in ("gt", "lt") and whole:
        step = dt.timedelta(days=1 if op == "gt" else -1)
        try:
            return [(f"{op}e", [(dt.date.fromisoformat(told[0]) + step).isoformat()])]
        except OverflowError:  # after the last day that there is
            pass
    return [(op, told)]


def _read(column: dict, item: dict) -> list[tuple[str, str, list[str]]]:
    """One condition of the request as (kind, op, values)."""
    given = item.get("value")
    values = given if isinstance(given, list) else [] if given is None else [given]
    op = "in" if item["op"] == "eq" else item["op"]
    kind = _kind(column, op, values)
    if kind == NUMBER:
        numbers = [number_key(value, True) for value in values]
        if _NOT_A_NUMBER.isdisjoint(numbers):
            return [("number", op, [str(number) for number in numbers])]
    if kind == TIME and None not in (moments := [date_key(v) for v in values]):
        return [("date", *one) for one in _days(op, values, moments)]
    return [("text", op, values)]


def _in_order(kind: str, low: str, high: str) -> bool:
    if kind == "date":  # the days of a range; a moment is told apart
        return len(low) == len(high) == 10 and low <= high
    return kind == "number" and float(low) <= float(high)


def _conditions(filters: list[dict], columns: list[dict]) -> list[dict]:
    """The conditions on the rows. "From" and "to" of one column are one range, and all that a
    column leaves out is one list."""
    found: dict[tuple[int, str, str], list[list[str]]] = {}
    for item in filters:
        at = item["column"]
        for kind, op, values in _read(columns[at], item):
            alike = found.setdefault((at, kind, op), [])
            if op == "ne" and alike:
                alike[0] += [value for value in values if value not in alike[0]]
            elif values not in alike:
                alike.append(list(values))
    for at, kind, op in list(found):
        low, high = found.get((at, kind, "gte"), []), found.get((at, kind, "lte"), [])
        if op != "gte" or len(low) != 1 or len(high) != 1:
            continue
        if _in_order(kind, low[0][0], high[0][0]):
            found.setdefault((at, kind, "between"), []).append([low[0][0], high[0][0]])
            del found[at, kind, "gte"], found[at, kind, "lte"]
    return [
        {
            "at": at,
            "column": clean(columns[at]["name"]),
            "kind": kind,
            "op": op,
            "values": [clean(value) for value in values[:LISTED]],
            "count": len(values),
        }
        for (at, kind, op), alike in found.items()
        for values in alike
    ]


def _groups(request: dict) -> list[tuple[int, str | None]]:
    """The columns that make the groups, with the period of a date."""
    if "category" in request:
        return [(request["category"], None)]
    if request["operation"] in ("frequency", "trend", "compare"):
        return [(request["column"], request.get("period"))]
    return [
        (key["column"], key.get("period")) if isinstance(key, dict) else (key, None)
        for key in request.get("group_by", [])
    ]


def _measures(request: dict) -> list[tuple[str, list[int]]]:
    operation = request["operation"]
    if operation in ("summary", "correlation"):
        return [(operation, request["columns"])]
    if operation == "distribution":
        return [(operation, [request["column"]])]
    if operation == "duplicates":
        return [(operation, [])]
    if operation == "ratio":
        over, under = request["numerator"], request["denominator"]
        if (over["fn"], under["fn"]) != ("sum", "unique"):
            raise ValueError("no question is about it")
        return [("per", [over["column"], under["column"]])]
    asked = request.get("measures") or [request.get("measure", {"fn": "count"})]
    return [(m["fn"], [m["column"]] if "column" in m else []) for m in asked]


def _side(value: str, period: str | None) -> str:
    """A side of a comparison as the result has it: a day of October stands for that month."""
    moment = date_key(value) if period else None
    return clean(period_key(moment, period) if moment else value)


def of(request: dict[str, Any] | None, columns: list[dict]) -> dict:
    """What the engine is asked to count in a table with these columns. No request is for repeated
    rows, which are counted over the whole table."""
    request = request or _WHOLE_ROWS
    names = [clean(column["name"]) for column in columns]
    measures, groups = _measures(request), _groups(request)
    conditions = _conditions(request.get("filters", []), columns)
    told = {at for _, used in measures for at in used}
    told |= {at for at, _ in groups} | {item.pop("at") for item in conditions}
    matters = detect.asked_by(columns) if request is not _WHOLE_ROWS else []
    return {
        "measures": [{"fn": fn, "columns": [names[at] for at in used]} for fn, used in measures],
        "groups": [{"column": names[at], "period": period} for at, period in groups],
        "compared": [
            _side(request[side], request.get("period"))
            for side in ("first", "second")
            if side in request
        ],
        "conditions": conditions,
        "whole": [names[matter[0]] for matter in matters if told.isdisjoint(matter)][:MOST],
        **({"average": "receipt"} if request["operation"] == "ratio" else {}),
    }


def left_out(request: dict[str, Any], done: dict[str, Any]) -> list[dict]:
    """Of the rows that were taken, how many have no number to add up: a price that was not
    written, a profit whose cost is not known. The result cannot show that they are missing."""
    used = {at for fn, columns in _measures(request) if fn in _NEEDS_A_NUMBER for at in columns}
    found = dict.fromkeys(sorted(used), 0)
    for warning in done.get("warnings", []):
        if warning["code"] in _LEFT_OUT and warning["column"] in found:
            found[warning["column"]] += warning["count"] or 0
    names = {column["index"]: clean(column["name"]) for column in done.get("columns", [])}
    return [{"column": names[at], "count": n} for at, n in found.items() if n and at in names]


def of_run(run: dict[str, Any]) -> dict | None:
    """The same for a stored run. It keeps only the columns that it read, so what was taken whole
    is not known; nothing is told when a condition is on a column that it does not name."""
    request, result = run["parameters"], run["result"]
    if run["operation"] not in _ASKED or not isinstance(result, dict) or not result.get("columns"):
        return None
    try:
        known = {column["index"]: column for column in result["columns"]}
        columns = _Known(known)
        told = of({"operation": run["operation"], **request}, columns) | {"whole": []}
        # Of a stored run only the names of the columns can tell whether it was about receipts.
        if "average" in told and not names_receipt(told["measures"][0]["columns"][1]):
            del told["average"]
        return told
    except (KeyError, IndexError, TypeError, ValueError):  # an operation of another kind
        return None


class _Known(list):
    """The columns of a table by position, of which only some are known."""

    def __init__(self, known: dict[int, dict]):
        blank = {"name": "", "type": "integer"}  # a kind that no question is about
        super().__init__(known.get(at, blank) for at in range(max(known) + 1))
        self._known = known

    def __getitem__(self, at):
        return self._known[at]
