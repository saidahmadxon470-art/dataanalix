"""Checks parameters before any data is read. Nothing here is turned into SQL or code."""

from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.analytics.source import Source

NUMBER, TIME, CATEGORY = "number", "time", "category"
KINDS = {
    "integer": NUMBER,
    "decimal": NUMBER,
    "date": TIME,
    "datetime": TIME,
    "boolean": CATEGORY,
    "text": CATEGORY,
    "empty": CATEGORY,
}
NUMERIC_FUNCTIONS = ("sum", "mean", "median", "min", "max", "variance", "std_dev")
FUNCTIONS = ("count", "unique", *NUMERIC_FUNCTIONS)
PERIODS = ("day", "week", "month", "quarter", "year")


def bad(code: str = "analysis_bad_parameter", column: int | None = None) -> AnalyticsError:
    return AnalyticsError(code, column)


def column(source: Source, index) -> int:
    if not isinstance(index, int) or isinstance(index, bool):
        raise bad("analysis_bad_column")
    if not 0 <= index < len(source.columns):
        raise bad("analysis_bad_column", index)
    return index


def columns(source: Source, indexes, *, least: int = 1, most: int = 20) -> list[int]:
    if not isinstance(indexes, list) or not least <= len(indexes) <= most:
        raise bad()
    chosen = [column(source, index) for index in indexes]
    if len(set(chosen)) != len(chosen):
        raise bad()
    return chosen


def choice(value, allowed: tuple[str, ...]) -> str:
    if value not in allowed:
        raise bad()
    return value


def number(value, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not low <= value <= high:
        raise bad()
    return value


def whole(value, low: int, high: int) -> int:
    if not isinstance(value, int):
        raise bad()
    return int(number(value, low, high))


def kind(source: Source, index: int) -> str:
    return KINDS[source.columns[index].type]


def measure(source: Source, spec) -> tuple[str, int | None]:
    """`{"fn": "sum", "column": 2}`. Only counting works without a column."""
    if not isinstance(spec, dict):
        raise bad()
    function = choice(spec.get("fn"), FUNCTIONS)
    index = spec.get("column")
    if index is None:
        if function != "count":
            raise bad("analysis_bad_column")
        return function, None
    index = column(source, index)
    # A text column may still be numbers with a few stray values; loading decides that.
    if function in NUMERIC_FUNCTIONS and source.columns[index].type in (
        "date",
        "datetime",
        "boolean",
    ):
        raise bad("analysis_wrong_type", index)
    return function, index
