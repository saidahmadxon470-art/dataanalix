"""Reads the needed columns, applies filters and turns text into typed values, batch by batch.

This is the only place where cells are interpreted, so both backends see the same values:
numbers as floats (NaN when absent), dates and periods as text that sorts in time order,
everything else as written. A cell that is empty or only spaces is missing.
"""

import datetime as dt
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

import numpy as np

from dataanalix_engine import values
from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.analytics.source import Source
from dataanalix_engine.analytics.validation import CATEGORY, NUMBER, TIME, bad, column, kind

BATCH = 50_000
# A text column is used as numbers or dates when this share of its filled cells are (as in
# profiling); the rest are left out and reported.
DOMINANT_SHARE = 0.9
ROW = "row"
# Larger numbers overflow when squared or added up, so they are reported as unreadable.
LARGEST = 1e150
# Distinct texts remembered per field: dates and categories repeat, parsing them is slow.
REMEMBERED = 100_000

Filter = tuple[int, Callable[[str | None], bool]]


@dataclass(frozen=True)
class Field:
    """A column as one kind of value. `period` cuts a date down to its month, quarter..."""

    column: int
    kind: str
    period: str | None = None

    @property
    def name(self) -> str:
        return f"c{self.column}_{self.period or self.kind}"


@dataclass
class Count:
    filled: int = 0
    missing: int = 0
    invalid: int = 0


@dataclass
class Loaded:
    rows: int = 0  # after filtering
    counts: dict[str, Count] = field(default_factory=dict)


def is_missing(value: str | None) -> bool:
    # isspace() knows the same characters as strip() and makes no copy.
    return value is None or not value or value.isspace()


def parse(value: str, what: str, comma: bool):
    """The typed value of a filled cell, or None if it cannot be read as that kind."""
    if what == NUMBER:
        number = values.number_key(value, comma)
        if number is None:
            return None
        number = float(number)
        return number if abs(number) <= LARGEST else None
    if what == TIME:
        return values.date_key(value)
    return value


def period_key(moment: str, period: str) -> str:
    """`moment` is ISO text. Weeks are ISO weeks: they start on Monday."""
    if period == "day":
        return moment[:10]
    if period == "month":
        return moment[:7]
    if period == "year":
        return moment[:4]
    if period == "quarter":
        return f"{moment[:4]}-Q{(int(moment[5:7]) - 1) // 3 + 1}"
    year, week, _ = dt.date.fromisoformat(moment[:10]).isocalendar()
    return f"{year:04d}-W{week:02d}"


# --- filters -------------------------------------------------------------------------------

ORDERED = ("gt", "gte", "lt", "lte", "between")
OPERATORS = ("eq", "ne", "in", "contains", "is_missing", "not_missing", *ORDERED)
MAX_FILTERS = 10
MAX_CHOICES = 100


def _compile(source: Source, spec) -> Filter:
    if not isinstance(spec, dict) or spec.get("op") not in OPERATORS:
        raise bad("analysis_bad_filter")
    index, op = column(source, spec.get("column")), spec["op"]
    if op == "is_missing":
        return index, is_missing
    if op == "not_missing":
        return index, lambda cell: not is_missing(cell)

    raw = spec.get("value")
    several = op in ("in", "between") or (op == "contains" and isinstance(raw, list))
    given = raw if several else [raw]
    if (
        not isinstance(given, list)
        or not 1 <= len(given) <= MAX_CHOICES
        or (op == "between" and len(given) != 2)
        or not all(isinstance(item, str) and len(item) <= 500 and item.strip() for item in given)
    ):
        raise bad("analysis_bad_filter", index)

    if op == "contains":  # any of the words
        needles = [item.casefold() for item in given]

        def holds(cell: str | None) -> bool:
            if is_missing(cell):
                return False
            text = cell.casefold()
            return any(needle in text for needle in needles)

        return index, holds

    what = kind(source, index)
    if what == CATEGORY and (named := getattr(source, "named", None)):
        given = [named(index, item) for item in given]  # "non" where the source says "Non"
    if what == CATEGORY and op in ORDERED:
        # "amount > 100" must still work when a stray "n/a" made the column text.
        what = NUMBER if parse(given[0], NUMBER, source.comma) is not None else TIME
    first = [parse(item, what, source.comma) for item in given]
    if any(item is None for item in first):
        raise bad("analysis_bad_filter", index)
    # A date without a time is the whole day: "up to 31 October" takes in that evening's sales.
    days = [
        item[:10] if what == TIME and ":" not in given[at] else "" for at, item in enumerate(first)
    ]
    last = [f"{day}T23:59:59" if day else item for day, item in zip(days, first, strict=True)]

    allowed, whole = frozenset(first), frozenset(filter(None, days))
    test = {
        "eq": lambda v: first[0] <= v <= last[0],
        "ne": lambda v: not first[0] <= v <= last[0],
        "in": (lambda v: v in allowed or v[:10] in whole) if whole else (lambda v: v in allowed),
        "gt": lambda v: v > last[0],
        "gte": lambda v: v >= first[0],
        "lt": lambda v: v < first[0],
        "lte": lambda v: v <= last[0],
        "between": lambda v: first[0] <= v <= last[1],
    }[op]

    def matches(cell: str | None) -> bool:
        # A missing or unreadable cell matches no comparison, "ne" included.
        if is_missing(cell):
            return False
        value = parse(cell, what, source.comma)
        return value is not None and test(value)

    return index, matches


def compile_filters(source: Source, filters) -> list[Filter]:
    if not isinstance(filters, list) or len(filters) > MAX_FILTERS:
        raise bad("analysis_bad_filter")
    return [_compile(source, spec) for spec in filters]


# --- loading -------------------------------------------------------------------------------


def load(
    source: Source, fields: list[Field], filters: list[Filter], deadline: float, loaded: Loaded
) -> Iterator[dict[str, np.ndarray]]:
    """Batches of typed columns. `loaded` is filled in while they are consumed."""
    needed = sorted({f.column for f in fields} | {index for index, _ in filters})
    position = {index: at + 1 for at, index in enumerate(needed)}
    loaded.counts = {f.name: Count() for f in fields}
    parsed: dict[str, dict] = {f.name: {} for f in fields}

    for batch in source.batches(needed, BATCH):
        if time.monotonic() > deadline:
            raise AnalyticsError("analysis_timeout")
        kept = [row for row in batch if all(test(row[position[c]]) for c, test in filters)]
        if not kept:
            continue
        loaded.rows += len(kept)
        out = {ROW: np.fromiter((row[0] for row in kept), dtype=np.int64, count=len(kept))}
        for item in fields:
            at, count = position[item.column], loaded.counts[item.name]
            seen = parsed[item.name]
            what = TIME if item.period else item.kind
            cells = np.empty(len(kept), dtype=np.float64 if what == NUMBER else object)
            for i, row in enumerate(kept):
                cell, value = row[at], None
                if is_missing(cell):
                    count.missing += 1
                else:
                    if cell in seen:
                        value = seen[cell]
                    else:
                        value = parse(cell, what, source.comma)
                        if value is not None and item.period:
                            value = period_key(value, item.period)
                        if len(seen) < REMEMBERED:
                            seen[cell] = value
                    if value is None:
                        count.invalid += 1
                    else:
                        count.filled += 1
                cells[i] = np.nan if value is None and what == NUMBER else value
            out[item.name] = cells
        yield out
