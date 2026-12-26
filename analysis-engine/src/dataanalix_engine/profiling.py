"""Profiles a table: what each column holds, what is missing, repeated or worth a look.

Deterministic and storage-free. A column arrives as its distinct values with their counts, so the
work and memory follow the number of different values, not the number of rows. Nothing is changed:
a finding is a rule that a cell matched, not a verdict that the cell is wrong.
"""

import heapq
import math
import re
from array import array
from collections.abc import Iterable

from dataanalix_engine import values
from dataanalix_engine.names import CODE, number_kind

VERSION = "3"

HIGH_MISSING_PERCENT = 20
# A text column is read as numbers or dates when at least this share of its filled cells are.
DOMINANT_SHARE = 0.9
# Tukey's "far out" fences: further than this many interquartile ranges from the middle half.
OUTLIER_IQR = 3
# On fewer rows than this, a column may have no value twice only by chance.
ENOUGH_ROWS = 20
# Comparing spellings keeps every distinct value in memory.
MAX_SPELLING_VALUES = 100_000
TOP = 5
EXAMPLES = 3
MAX_TEXT = 100

PLACEHOLDERS = frozenset(
    ["na", "n/a", "null", "none", "nan", "-", "--", "?"]
    + ["#n/a", "#div/0!", "#ref!", "#value!", "#name?", "#num!"]
)

_DATE_SHAPES = (
    ("YYYY-MM-DD", re.compile(r"\d{4}-\d{2}-\d{2}")),
    ("YYYY-MM-DD HH:MM", re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?")),
    ("DD.MM.YYYY", re.compile(r"\d{2}\.\d{2}\.\d{4}")),
    ("DD.MM.YYYY HH:MM", re.compile(r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}(:\d{2})?")),
)

Group = tuple[str | None, int, int]  # value, how many cells hold it, first row that does


def percent(part: int, whole: int) -> float:
    return round(100 * part / whole, 2) if whole else 0.0


def _short(text: str) -> str:
    text = text.replace("\x00", "")  # cannot be stored as JSON in PostgreSQL
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + "…"


def _date_shape(text: str) -> str | None:
    return next((name for name, shape in _DATE_SHAPES if shape.fullmatch(text)), None)


class _Finding:
    """Counts the cells one rule matched and keeps the first few as examples."""

    def __init__(self):
        self.count = 0
        self._examples: list[tuple[int, str]] = []  # a heap of the earliest rows

    def add(self, value: str, count: int, row: int) -> None:
        self.count += count
        item = (-row, value)
        if len(self._examples) < EXAMPLES:
            heapq.heappush(self._examples, item)
        elif item > self._examples[0]:
            heapq.heapreplace(self._examples, item)

    def result(self, code: str, rows: int) -> dict:
        return {
            "code": code,
            "count": self.count,
            "percent": percent(self.count, rows),
            "examples": [
                {"row": -row, "value": _short(value)}
                for row, value in sorted(self._examples, reverse=True)
            ],
        }


class _Numbers:
    """A column's numbers as flat arrays: a few bytes each, however many differ."""

    def __init__(self):
        self.values, self.counts, self.rows = array("d"), array("q"), array("q")
        self.cells = 0
        self.integers = True
        self.low: tuple[float, str] | None = None  # number, as written
        self.high: tuple[float, str] | None = None

    def add(self, number: float, text: str, count: int, row: int) -> None:
        self.values.append(number)
        self.counts.append(count)
        self.rows.append(row)
        self.cells += count
        self.integers = self.integers and number.is_integer()
        if self.low is None or number < self.low[0]:
            self.low = number, text
        if self.high is None or number > self.high[0]:
            self.high = number, text


def profile_column(name: str, kind: str, groups: Iterable[Group], *, comma: bool = False) -> dict:
    """`kind` is the detected type; `comma` says whether "1,5" is a number in this file.

    `groups` is read once and not kept: only numbers, a few examples and, for text, a bounded
    set of spellings stay in memory.
    """
    rows = nulls = empties = blanks = text_bytes = unique = filled_cells = plain_cells = 0
    placeholder, spaces, invalid_date, not_finite = _Finding(), _Finding(), _Finding(), _Finding()
    not_number, not_date = _Finding(), _Finding()  # what would be left over, either way
    numbers = _Numbers()
    date_cells = 0
    date_low = date_high = ""
    formats: set[str] = set()
    spellings: dict[str, list[tuple[str, int, int]]] | None = {} if kind == "text" else None
    top: list[tuple[int, int, str]] = []  # a heap of (count, -first row, value)

    for value, count, first in groups:
        rows += count
        if value is None:
            nulls += count
            continue
        text_bytes += len(value.encode()) * count
        if not value:
            empties += count
            continue
        text = value.strip()
        if not text:
            blanks += count
            continue
        unique += 1
        filled_cells += count
        if count > 1:
            item = (count, -first, value)
            if len(top) < TOP:
                heapq.heappush(top, item)
            elif item > top[0]:
                heapq.heapreplace(top, item)
        if spellings is not None:
            if unique > MAX_SPELLING_VALUES:
                spellings = None
            else:
                key = " ".join(text.split()).casefold()
                spellings.setdefault(key, []).append((value, count, first))
        if text != value:
            spaces.add(value, count, first)
        if text.lower() in PLACEHOLDERS:
            placeholder.add(value, count, first)
            continue
        plain_cells += count

        number = values.number_key(value, comma)
        if number is not None:
            try:
                number = float(number)
            except OverflowError:
                number = math.inf
            if math.isfinite(number):
                numbers.add(number, text, count, first)
            else:
                not_finite.add(value, count, first)
            not_date.add(value, count, first)
            continue
        not_number.add(value, count, first)
        shape = _date_shape(text)
        if not shape:
            not_date.add(value, count, first)
        elif key := values.date_key(text):
            date_cells += count
            date_low = min(date_low or key, key)
            date_high = max(date_high, key)
            formats.add(shape)
        else:
            invalid_date.add(value, count, first)

    missing = nulls + empties + blanks
    read_as = None
    if kind in ("integer", "decimal", "date", "datetime"):
        read_as = kind
    elif kind == "text" and plain_cells:
        if numbers.cells >= DOMINANT_SHARE * plain_cells:
            read_as = "integer" if numbers.integers else "decimal"
        elif date_cells >= DOMINANT_SHARE * plain_cells:
            read_as = "datetime" if any(shape.endswith("HH:MM") for shape in formats) else "date"

    findings = []

    def found(code: str, finding: _Finding, **extra) -> None:
        if finding.count:
            findings.append(finding.result(code, rows) | extra)

    def note(code: str, count: int) -> None:
        finding = {"code": code, "count": count, "percent": percent(count, rows)}
        findings.append(finding | {"examples": []})

    if rows and not filled_cells:
        note("all_missing", missing)
    elif rows and percent(missing, rows) >= HIGH_MISSING_PERCENT:
        note("high_missing", missing)
    if unique == 1 and filled_cells > 1:
        note("constant", filled_cells)

    numeric = date = None
    if read_as in ("integer", "decimal") and numbers.cells:
        numeric, outliers = _numeric(numbers)
        found("outlier", outliers)
    if read_as in ("date", "datetime") and date_cells:
        low, high = date_low, date_high
        if read_as == "date":
            low, high = low[:10], high[:10]
        date = {"formats": sorted(formats), "min": low, "max": high}
        if len({shape.removesuffix(" HH:MM") for shape in formats}) > 1:
            note("mixed_date_formats", date_cells)

    if kind == "text" and read_as:
        # An impossible date is not repeated here: it has a finding of its own.
        others = not_date if read_as in ("date", "datetime") else not_number
        found("mixed_type", others, expected=read_as)
    found("invalid_date", invalid_date)
    found("not_finite", not_finite)
    found("placeholder", placeholder)
    found("surrounding_space", spaces)

    unchecked = []
    if kind == "text" and not read_as:
        if spellings is None:
            unchecked.append("inconsistent_spelling")
        else:
            found("inconsistent_spelling", _spellings(spellings))

    used = numbers.cells if numeric else date_cells if date else filled_cells
    return {
        "name": _short(name),
        "type": kind,
        "read_as": read_as if kind == "text" else None,
        "missing": missing,
        "missing_percent": percent(missing, rows),
        "nulls": nulls,
        "empties": empties,
        "blanks": blanks,
        "unique": unique,
        "top": [
            {"value": _short(value), "count": count}
            for count, _, value in sorted(top, reverse=True)
        ],
        "numeric": numeric,
        "date": date,
        # Filled cells that the statistics above leave out.
        "excluded": filled_cells - used,
        "findings": findings,
        "unchecked": unchecked,
        "text_bytes": text_bytes,
    }


def _numeric(numbers: _Numbers) -> tuple[dict, _Finding]:
    found, counts = numbers.values, numbers.counts
    n = numbers.cells
    order = array("q", sorted(range(len(found)), key=found.__getitem__))

    def quantiles(*fractions: float) -> list[float]:
        """Linear interpolation between the two nearest ranks, as NumPy and Excel do."""
        wanted = []
        for fraction in fractions:
            position = (n - 1) * fraction
            wanted.append((int(position), position - int(position)))
        ranks = sorted({r for low, _ in wanted for r in (low, min(low + 1, n - 1))})
        at, seen, count, number, items = {}, 0, 0, 0.0, iter(order)
        for rank in ranks:  # one walk over the sorted values
            while rank >= seen + count:
                seen += count
                i = next(items)
                number, count = found[i], counts[i]
            at[rank] = number
        return [at[low] * (1 - part) + at[min(low + 1, n - 1)] * part for low, part in wanted]

    q1, median, q3 = quantiles(0.25, 0.5, 0.75)
    try:
        mean = math.fsum(v * c for v, c in zip(found, counts, strict=True)) / n
        squares = math.fsum(c * (v - mean) * (v - mean) for v, c in zip(found, counts, strict=True))
        std = math.sqrt(squares / (n - 1)) if n > 1 else None
    except (OverflowError, ValueError):  # values near the limit of what a number can hold
        mean = std = None

    def finite(value: float | None) -> float | None:
        return value if value is not None and math.isfinite(value) else None

    outliers = _Finding()
    spread = q3 - q1
    if n >= 4 and spread > 0:
        low, high = q1 - OUTLIER_IQR * spread, q3 + OUTLIER_IQR * spread
        for number, count, row in zip(found, counts, numbers.rows, strict=True):
            if number < low or number > high:
                outliers.add(format(number, ".15g"), count, row)
    stats = {
        "count": n,
        "min": numbers.low[1],  # as written, so long numbers keep every digit
        "max": numbers.high[1],
        "mean": finite(mean),
        "median": finite(median),
        "stddev": finite(std),
    }
    return stats, outliers


def _spellings(groups: dict[str, list[tuple[str, int, int]]]) -> _Finding:
    """Values that differ only in letter case or spacing from a more common one."""
    finding = _Finding()
    for variants in groups.values():
        if len(variants) > 1:
            common = min(variants, key=lambda g: (-g[1], g[2]))
            for value, count, first in variants:
                if value != common[0]:
                    finding.add(value, count, first)
    return finding


def summarise(rows: int, columns: list[dict], copies: Iterable[tuple[int, int]]) -> dict:
    """The whole table. `copies` is (size, first row) for each set of identical rows."""
    duplicates = sets = 0
    examples: list[int] = []
    for size, first in copies:
        duplicates += size - 1
        sets += 1
        examples.append(first)
        if len(examples) > 100:
            examples = sorted(examples)[:EXAMPLES]
    cells = rows * len(columns)
    missing = sum(column["missing"] for column in columns)
    return {
        "rows": rows,
        "cells": cells,
        "text_bytes": sum(column["text_bytes"] for column in columns),
        "missing_cells": missing,
        "complete_percent": percent(cells - missing, cells) if cells else None,
        "duplicate_rows": duplicates,
        "duplicate_percent": percent(duplicates, rows),
        "duplicate_sets": sets,
        "duplicate_examples": sorted(examples)[:EXAMPLES],
        "key_column": _key(rows - duplicates, columns),
        "columns": columns,
    }


def _key(different: int, columns: list[dict]) -> int | None:
    """The first column with a value of its own on each of the different rows, such as a receipt
    number. With one, a repeated row is the same record again; without one it may as well be
    another sale of the same goods on the same day."""
    for at, column in enumerate(columns):
        if column["unique"] == different and not column["missing"]:
            if different >= ENOUGH_ROWS or number_kind(column["name"]) == CODE:
                return at
    return None
