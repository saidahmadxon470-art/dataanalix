"""What can stand in the empty cells of a sheet, by the sheet's own word.

An analyst first looks whether the file itself knows the missing value: the sum of a sale follows
from its price and its number of pieces, and the kind of a good from the good's other rows. Such a
value is put back, not guessed. Before one is offered, the rows that have everything must prove the
rule. What nothing proves stays empty, and the person decides (docs/cleaning.md).
"""

import itertools
import math
from collections import Counter, defaultdict

from dataanalix_engine import cleaning, names, values

NUMBERS = ("integer", "decimal")
SAMPLE = 20_000  # rows that a rule is proven on
MOST_COLUMNS = 12  # looked at as the source of a value, so that wide sheets stay quick
PROOF = 5  # rows that must agree, at least
AGREE = 0.98  # of the rows, or of the names, that a rule must hold for
NO_CHANCE = 0.5  # a rule that would hold for so many names by chance says nothing


def calculated(way: str, first: float | None, second: float | None) -> float | None:
    if first is None or second is None or way == "quotient" and not second:
        return None
    found = first * second if way == "product" else first / second
    return found if math.isfinite(found) else None


def advised(name: str, kind: str) -> str | None:
    """What an analyst would usually do with empty cells that nothing in the file tells. It is a
    habit and not a fact, so it is only taken when the person asks for it. None: leave them."""
    if kind in ("date", "datetime"):
        return "previous"  # sales are written one after another
    if kind == "text":
        return "unknown"
    if kind not in NUMBERS:
        return None
    holds = names.number_kind(name)
    if holds == names.CODE:
        return None  # a made-up number would be taken for someone's
    if holds in (names.AMOUNT, names.WORTH, names.PAID):
        return "drop"  # an invented sum would be money that nobody paid
    return "zero" if holds == names.DISCOUNT else "median"


def find(work, types: list[str], missing: list[int], rows: int) -> list[dict]:
    """For each column with empty cells: how many, and the step that restores them, if any does."""
    gaps = [at for at, count in enumerate(missing) if 0 < count]
    if not gaps or not rows:
        return []
    every = ", ".join(f"c{i:d}" for i in range(work.width))
    sample = work.db.execute(f"select {every} from {work.table} order by n limit {SAMPLE:d}")
    cells = [["" if cleaning.is_blank(v) else v.strip() for v in row] for row in sample]
    numbers = [at for at, kind in enumerate(types) if kind in NUMBERS and missing[at] < rows]
    keys = {
        at: [values.number_key(row[at], work.comma) if row[at] else None for row in cells]
        for at in numbers[:MOST_COLUMNS]
    }
    texts = [at for at, kind in enumerate(types) if kind == "text" and missing[at] < rows]
    receipts = [
        at
        for at, kind in enumerate(types)
        if kind not in ("date", "datetime")
        and missing[at] < rows
        and names.is_receipt(work.names[at])
    ]
    found = []
    for at in gaps:
        step, count = None, 0
        if at in keys:
            step, count = _by_numbers(work, at, types[at], keys)
        if not count and missing[at] < rows and types[at] not in ("date", "datetime"):
            step, count = _by_name(work, at, cells, texts[:MOST_COLUMNS])
        if types[at] not in NUMBERS and missing[at] < rows:
            step, count = max(
                (step, count), _by_receipt(work, at, cells, receipts), key=lambda way: way[1]
            )
        advice = advised(work.names[at], types[at])
        found.append(
            {"column": at, "missing": missing[at], "restored": count, "step": step,
             "advised": advice}
        )  # fmt: skip
    return found


def _by_numbers(work, at: int, kind: str, keys: dict[int, list]) -> tuple[dict | None, int]:
    others = [other for other in keys if other != at]
    ways = [("product", pair) for pair in itertools.combinations(others, 2)]
    ways += [("quotient", pair) for pair in itertools.permutations(others, 2)]
    for way, (first, second) in ways:
        seen, right, different = 0, 0, set()
        for wanted, one, two in zip(keys[at], keys[first], keys[second], strict=True):
            value = calculated(way, one, two)
            if value is None or wanted is None:
                continue
            seen += 1
            right += math.isclose(value, wanted, rel_tol=0.001, abs_tol=0.01)
            different.add(wanted)
            if seen - right > len(keys[at]) * (1 - AGREE):
                break  # wrong too often already: no need to look at the rest
        if len(different) >= PROOF and right >= seen * AGREE:
            step = {"op": "fill", "column": at, "method": way, "of": [first, second]}
            return _worth(step, work.fillable(at, kind, way, first, second))
    return None, 0


def _by_receipt(work, at: int, cells: list[list[str]], receipts: list[int]):
    """The day, the branch or the way of paying, from the other lines of the same receipt. Only a
    receipt whose lines all agree gives a value."""
    best: tuple[dict | None, int] = (None, 0)
    for by in receipts:
        if by == at:
            continue
        groups = defaultdict(list)
        for row in cells:
            if row[at] and row[by]:
                groups[row[by]].append(row[at])
        several = [group for group in groups.values() if len(group) > 1]
        one = sum(len(set(group)) == 1 for group in several)
        if len(several) < PROOF or one < len(several) * AGREE:
            continue
        step = {"op": "fill", "column": at, "method": "same", "of": [by]}
        best = max(best, _worth(step, work.known(at, by)), key=lambda way: way[1])
    return best


def _by_name(work, at: int, cells: list[list[str]], names: list[int]) -> tuple[dict | None, int]:
    shares = Counter(row[at] for row in cells if row[at])
    total = sum(shares.values())
    if len(shares) < 2:
        return None, 0
    best: tuple[dict | None, int] = (None, 0)
    for by in names:
        if by == at:
            continue
        groups = defaultdict(Counter)
        for row in cells:
            if row[at] and row[by]:
                groups[row[by]][row[at]] += 1
        sizes = Counter(sum(group.values()) for group in groups.values())
        repeated = sum(count for size, count in sizes.items() if size > 1)
        if repeated < 3:
            continue
        one = sum(len(group) == 1 < sum(group.values()) for group in groups.values())
        # In a column that nearly always says the same, any two rows agree.
        chance = sum(
            count * sum((n / total) ** size for n in shares.values())
            for size, count in sizes.items()
            if size > 1
        )
        if one < repeated * AGREE or chance > repeated * NO_CHANCE:
            continue
        step = {"op": "fill", "column": at, "method": "same", "of": [by]}
        best = max(best, _worth(step, work.known(at, by)), key=lambda way: way[1])
    return best


def _worth(step: dict, count: int) -> tuple[dict | None, int]:
    return (step | {"value": None}, count) if count else (None, 0)
