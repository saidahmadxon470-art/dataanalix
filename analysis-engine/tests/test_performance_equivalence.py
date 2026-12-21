"""Speed-ups that must not change an answer, checked against the plain way of doing the same.

Each fast path added in Phase 25 (see docs/performance.md) is compared here with a copy of the
slow path it replaced, on awkward input as well as ordinary input.
"""

import random

import pytest

from dataanalix_engine import values
from dataanalix_engine.analytics import MemorySource, loading
from dataanalix_engine.verification import recompute

NASTY = [
    "", " ", "\t", "\u00a0", "\u2003", "\x85", "\x1c", "0", "007", "-1", "+5", "1,5", "1.5",
    "1e5", "1e999", "NaN", "inf", "true", "FALSE", "True ", " 12 ", "2026-01-05", "2026-13-40",
    "05.01.2026", "2026-01-05 10:30", "2026-01-05T10:30:00", "12/05/2026", "text", "Text", "é",
]  # fmt: skip


class SlowDetector:
    """What `values.Detector` was before it remembered the values it had seen."""

    def __init__(self, comma: bool):
        self._comma = comma
        self._possible = {"boolean", "integer", "decimal", "date", "datetime"}
        self._seen = False

    def add(self, value):
        if value is None or not value.strip():
            return
        self._seen = True
        possible = self._possible
        if not possible:
            return
        if "boolean" in possible and values.boolean_key(value) is None:
            possible.discard("boolean")
        if "integer" in possible and not values._INTEGER.fullmatch(value.strip()):
            possible.discard("integer")
        if "decimal" in possible and values.number_key(value, self._comma) is None:
            possible.discard("decimal")
        if possible & {"date", "datetime"}:
            key = values.date_key(value)
            if key is None:
                possible.difference_update({"date", "datetime"})
            elif len(value.strip()) > 10:
                possible.discard("date")

    @property
    def result(self):
        if not self._seen:
            return "empty"
        for kind in ("boolean", "integer", "decimal", "date", "datetime"):
            if kind in self._possible:
                return kind
        return "text"


def columns(seed: int):
    """Many small columns: some clean, some with one stray value, some repeating heavily."""
    rng = random.Random(seed)
    pools = [
        ["1", "2", "3"], ["1.5", "2,5", "3"], ["2026-01-05", "2026-02-10", "05.01.2026"],
        ["2026-01-05 10:30", "2026-01-06 11:00"], ["true", "false", "TRUE"], ["a", "b", "c"],
        ["", " ", "1"], NASTY,
    ]  # fmt: skip
    for _ in range(300):
        pool = rng.choice(pools)
        size = rng.choice([0, 1, 2, 5, 50, 3000])  # 3000 repeats: past the remembered values
        yield [rng.choice(pool + [None]) for _ in range(size)]


@pytest.mark.parametrize("comma", [False, True])
def test_a_detector_that_remembers_values_gives_the_same_type_as_one_that_does_not(comma):
    for number, cells in enumerate(columns(1)):
        fast, slow = values.Detector(comma), SlowDetector(comma)
        for cell in cells:
            fast.add(cell)
            slow.add(cell)
        assert fast.result == slow.result, (number, cells[:6])


def test_a_detector_still_notices_a_late_value_after_remembering_many_early_ones():
    cells = [str(i) for i in range(values.REMEMBERED * 2)] + ["not a number"]
    fast, slow = values.Detector(False), SlowDetector(False)
    for cell in cells:
        fast.add(cell)
        slow.add(cell)
    assert fast.result == slow.result == "text"


def test_is_missing_means_what_strip_meant_for_every_character():
    for code in range(0x110000):
        if 0xD800 <= code <= 0xDFFF:
            continue
        for text in (chr(code), chr(code) * 3, chr(code) + "x"):
            assert loading.is_missing(text) == (not text.strip()), hex(code)
    assert loading.is_missing(None) and loading.is_missing("")


def slow_typed(table, column, kind, period=None):
    """`Table.typed` before equal cells were read once."""
    position, out = table.at[column], []
    for row in table.rows:
        cell = row[position]
        if loading.is_missing(cell):
            out.append(None)
        elif kind == recompute.CATEGORY:
            out.append(cell)
        else:
            value = loading.parse(cell, kind, table.source.comma)
            if value is not None and period:
                value = loading.period_key(value, period)
            out.append(value)
    return out


@pytest.mark.parametrize("remembered", [100_000, 3])
def test_the_verifier_reads_a_column_as_it_did_before_it_remembered_cells(monkeypatch, remembered):
    monkeypatch.setattr(recompute, "REMEMBERED", remembered)  # 3: the cache fills up and stops
    rng = random.Random(7)
    rows = [
        [rng.choice(NASTY + [None]), rng.choice(NASTY), str(rng.randint(0, 9))] for _ in range(2000)
    ]
    source = MemorySource(["a", "b", "c"], rows)
    table = recompute.Table(source, [0, 1, 2], [], max_cells=10**9, seconds=60)
    for column in (0, 1, 2):
        for kind, period in (
            (recompute.NUMBER, None), (recompute.CATEGORY, None), (recompute.TIME, None),
            (recompute.TIME, "month"), (recompute.TIME, "week"),
        ):  # fmt: skip
            table._typed.clear()
            assert table.typed(column, kind, period) == slow_typed(table, column, kind, period)
