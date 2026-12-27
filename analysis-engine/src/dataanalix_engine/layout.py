"""Which rows of a sheet are its table: where the header is, and which rows only add others up.

People write a title above a table and a total below it. Read as ordinary rows, a title hides the
names of the columns and a total doubles every sum. A row is left out only when there is evidence:
its label and its empty cells, or its own number. What was left out is always told.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from dataanalix_engine import across
from dataanalix_engine.names import (
    AMOUNT,
    CODE,
    FIGURE,
    PRICE,
    SHARE,
    is_average,
    total_label,
)
from dataanalix_engine.reading import is_value

Cells = list[str | None]

# The header is looked for among this many rows with something in them.
HEAD_ROWS = 30
# A column is expected to be filled when at least this share of its rows are.
USUAL = 0.9
# Totals of totals: how many earlier totals a sum may start after.
STARTS = 50
# A total row may have a number in these columns too, but it is not the sum of the others.
_NOT_SUMS = frozenset([SHARE, FIGURE])

_LABELS = (
    "jami жами itog итог vsego всего total umumiy умумий hammasi ҳаммаси barchasi барчаси"
    " yakun якун rtacha ртача average avg сред"
).split()

TOTAL = "total"  # left out
ROW = "row"  # an ordinary row
DOUBT = "doubt"  # kept, but it may be a total


def blank(cell: str | None) -> bool:
    return cell is None or not cell or cell.isspace()


def once_a_day(days: Iterable[str | None]) -> bool:
    """Whether each date of a column stands only on the first row of its day, so that the empty
    cells under it belong to it as well. Then many cells are empty, the first is not, and the
    dates follow one another without being repeated. In any other column an empty cell is a date
    that is not known: those of a sorted sheet are all at its end."""
    rows = filled = later = earlier = repeated = between = waiting = 0
    last = above = None
    for day in days:
        rows += 1
        if day is None:
            if rows == 1:
                return False
            above = None
            waiting += 1
            continue
        filled += 1
        between, waiting = between + waiting, 0
        repeated += day == above
        if last is not None:
            later, earlier = later + (day > last), earlier + (day < last)
        last = above = day
    empty, odd = rows - filled, repeated + min(later, earlier)
    return between > 1 and between * 4 >= empty and empty * 3 >= rows and odd * 20 <= filled


def header_at(rows: list[Cells]) -> int:
    """The position of the header among the first rows of a sheet. That is the first one, unless
    it is clearly narrower than the table and a later row names the columns, or its days."""
    if (at := across.header_at(rows)) is not None:
        return at
    filled = [sum(not blank(cell) for cell in row) for row in rows]
    usual = max((n for n in filled if filled.count(n) > 1), default=max(filled, default=0))
    if not rows or filled[0] * 2 > usual:
        return 0
    for at, row in enumerate(rows):
        names = [cell for cell in row if not blank(cell)]
        if (
            len(names) * 10 >= usual * 6
            and len(set(names)) * 2 > len(names)
            and not any(is_value(name) for name in names)
            and any(is_value(c) for later in rows[at + 1 :] for c in later if not blank(c))
        ):
            return at
    return 0


def numbers_columns(cells: Cells) -> bool:
    """Whether a row under the header only numbers the columns, "1, 2, 3, 4", as printed forms do.
    A sale is not written so."""
    filled = [cell.strip() for cell in cells if not blank(cell)]
    return len(filled) > 3 and filled == [str(n) for n in range(1, len(filled) + 1)]


def may_be_total(text: str) -> bool:
    """A quick look at rows written in small letters: whether `label_of` is worth asking."""
    return any(label in text for label in _LABELS)


def label_of(cells: Cells) -> int | None:
    """The first cell that labels a row as a total."""
    for at, cell in enumerate(cells):
        if cell and may_be_total(cell.casefold()) and total_label(cell):
            return at
    return None


def only_values(cells: Cells) -> bool:
    """Whether a row has numbers and dates in it, but no words."""
    return all(is_value(cell) for cell in cells if not blank(cell))


@dataclass
class Piece:
    """The ordinary rows between two rows that may be totals: how many, and the sums of some of
    their number columns."""

    rows: int
    sums: dict[int, float]

    def add(self, other: Piece, sign: int = 1) -> None:
        self.rows += sign * other.rows
        for column in self.sums:
            self.sums[column] += sign * other.sums.get(column, 0)


class _Held:
    """What is seen on a row that may be a total."""

    def __init__(self, cells: Cells, sheet: Around, last: bool):
        filled = [at for at, cell in enumerate(cells) if not blank(cell)]
        self.cells, self.last = cells, last
        self.own: dict[int, float] = {}  # its numbers that may be sums
        self.words: list[int] = []  # the cells that are neither numbers nor dates
        self.marked = False  # it has a date or a code, as a sale does
        self.priced = False
        for at in filled:
            number = sheet.numbers[at](cells[at]) if at in sheet.numbers else None
            if number is None and not is_value(cells[at]):
                self.words.append(at)
            elif number is None or sheet.kinds[at] == CODE:
                self.marked = True
            elif sheet.kinds[at] == PRICE:
                self.priced = True
            elif number and sheet.kinds[at] not in _NOT_SUMS:
                self.own[at] = number
        self.at = label_of(cells)
        self.label = None if self.at is None else total_label(cells[self.at])
        self.alone = self.words == [self.at] and not self.marked  # a label and numbers only
        # Nothing where nearly every row has something.
        self.emptier = any(at != self.at and at not in filled for at in sheet.usual)
        self.money = {at for at in self.own if sheet.kinds[at] == AMOUNT} or set(self.own)

    def near(self, sums: dict[int, float], before: dict[int, float] | None = None) -> set[int]:
        """Which of its numbers are the sums of their columns."""
        return {
            at
            for at, number in self.own.items()
            if at in sums and _near(number, sums[at] - (before[at] if before else 0))
        }


@dataclass
class Around:
    """What rows that may be totals are judged by: the ordinary rows of their sheet."""

    pieces: list[Piece]  # `pieces[i]` comes just before the held row i; one more after them all
    numbers: dict[int, Callable[[str], float | None]]  # reads the cells of the number columns
    kinds: dict[int, str | None]  # what each of these holds, by its name
    usual: set[int]  # the columns filled on nearly every row
    names_in: Callable[[int, int], set[str]]  # the texts of a piece's column, folded
    seen: Callable[[int, str], bool]  # whether some row has this very text in that column


def goods_among(held: list[Cells]) -> list[int]:
    """Which of these rows are plainly not totals. For a short table of nothing but goods called
    "Total …", where no other row shows what an ordinary one looks like."""
    filled = [sum(not blank(cell) for cell in cells) for cells in held]
    labels = [total_label(cells[at]) if (at := label_of(cells)) is not None else None
              for cells in held]  # fmt: skip
    return [
        at
        for at, label in enumerate(labels)
        if filled[at] == max(filled) and (label is None or (label.weak and not label.exact))
    ]


def judge_totals(held: list[Cells], sheet: Around) -> list[tuple[str, bool | None]]:
    """What each held row is, and whether its number equals the sum of its rows (None: it has
    none, or it adds something else up). `held` are the rows with a total's label, and the last
    ones of the sheet."""
    pieces = sheet.pieces
    rows = [
        _Held(cells, sheet, at == len(held) - 1 and not pieces[-1].rows)
        for at, cells in enumerate(held)
    ]
    goods = {row.cells[row.at] for row in rows if row.at is not None and _is_sold(row)}
    in_table = [_is_sold(row) if row.label else not _is_under(row, sheet) for row in rows]

    # The first total after which nothing of the table follows.
    closing = len(rows)
    for at in reversed(range(len(rows))):
        if pieces[at + 1].rows or (in_table[at] and not _is_bare(rows[at])):
            break
        if rows[at].label and rows[at].label.exact and rows[at].alone:
            closing = at
        if in_table[at]:
            break

    so_far = Piece(0, dict.fromkeys(pieces[0].sums, 0.0))
    below = Piece(0, dict(so_far.sums))
    for piece in pieces:
        below.add(piece)
    groups = _Groups(sheet)
    starts = [Piece(0, dict(so_far.sums))]  # where a sum may begin: the top, and after a total
    found: list[tuple[str, bool | None]] = []

    for at, row in enumerate(rows):
        so_far.add(pieces[at])
        below.add(pieces[at], sign=-1)
        near, count = set(), 0  # its numbers that are sums, and of how many rows
        for start in [starts[0], *starts[1:][-STARTS:]]:
            some, since = row.near(so_far.sums, start.sums), so_far.rows - start.rows
            if some and since and (len(some), since) > (len(near), count):
                near, count = some, since
        if not near and row.label:  # some tables have the total on top
            for following in (pieces[at + 1], below):
                if following.rows > 1 and (some := row.near(following.sums)):
                    near, count = some, following.rows

        if row.label:
            known = row.label.weak and bool(near) and groups.has(at, row.at, row.label.rest)
            verdict = _verdict(row, near, count, known, row.cells[row.at] in goods)
        elif _is_bare(row):
            verdict = TOTAL if row.last and near and count == so_far.rows else DOUBT
        else:
            verdict = ROW
        agrees = bool(near & row.money) if row.own else None
        if row.label and is_average(row.cells[row.at]):
            agrees = None
        if at > closing:  # payments, a profit or signatures under the last total
            verdict, agrees = TOTAL, agrees or (False if _is_plain(row) else None)

        if verdict == TOTAL:
            starts.append(Piece(so_far.rows, dict(so_far.sums)))
            groups = _Groups(sheet, at + 1)
        else:
            so_far.add(Piece(1, row.own))
        found.append((verdict, None if verdict == ROW else agrees))
    return found


class _Groups:
    """The names met since the last total: "Tea Total" adds the rows called "Tea" up."""

    def __init__(self, sheet: Around, first: int = 0):
        self._sheet, self._first = sheet, first
        self._found: dict[int, set[str]] = {}  # by column
        self._next: dict[int, int] = {}  # the piece to look into next

    def has(self, last: int, column: int, name: str) -> bool:
        found = self._found.setdefault(column, set())
        for piece in range(self._next.get(column, self._first), last + 1):
            found |= self._sheet.names_in(piece, column)
        self._next[column] = last + 1
        return bool(name) and name in found


def _verdict(row: _Held, near: set[int], count: int, known: bool, sold: bool) -> str:
    """What a row with a total's label is."""
    label, adds_up = row.label, len(near) * 2 > len(row.own)
    if label.exact and row.alone:
        sure = near or row.emptier or row.last or not label.weak
        return TOTAL if sure else DOUBT
    if not label.weak:  # "Un jami", or "Jami" beside a date
        if adds_up or (row.alone and not row.priced) or (label.exact and row.emptier):
            return TOTAL
        return DOUBT if row.emptier or label.exact else ROW
    if sold or (row.marked and not label.exact):
        return ROW
    if adds_up and (known or (row.emptier and count > 1)):
        return TOTAL
    return DOUBT if adds_up or (row.emptier and len(row.words) == 1) else ROW


def _is_sold(row: _Held) -> bool:
    """Whether a row with a label like "Colgate Total" is plainly a sale: it is as full as the
    others, or has a date, a code or a second name."""
    if not row.label.weak or row.alone and row.label.exact:
        return False
    return not row.emptier or (not row.label.exact and (row.marked or len(row.words) > 1))


def _is_bare(row: _Held) -> bool:
    """Nothing but numbers, and fewer than usual: perhaps a total that nobody labelled."""
    return bool(row.own) and not (row.label or row.words or row.marked) and row.emptier


def _is_under(row: _Held, sheet: Around) -> bool:
    """Whether a row without a label may be something written under a total rather than a sale
    with an empty cell: a signature, or one name that is not among the goods, and its number."""
    if not row.own:
        return True
    if not row.emptier or row.marked or len(row.words) != 1:
        return False
    return not sheet.seen(row.words[0], row.cells[row.words[0]])


def _is_plain(row: _Held) -> bool:
    return bool(row.label and row.label.exact and row.alone and row.own and not row.label.rest)


def _near(written: float, counted: float) -> bool:
    """Equal, apart from rounding: totals are often shown without the last digits."""
    return abs(written - counted) <= max(1.0 if abs(written) >= 1000 else 0.01, abs(written) / 1e6)
