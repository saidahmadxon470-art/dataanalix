"""A dataset file turned into a throwaway SQLite database that can be paged.

SQLite ships with Python, keeps memory flat for large files and takes every value as a
parameter. The index is a cache: it can be deleted at any time and built again from the
original. A later engine (DuckDB, Polars) would replace this module, not its callers.

This is the one place where a file's way of writing is understood. Money and dates written loosely
are kept in the standard form, titles and total rows are left out of the table, and each such
conclusion is a note, so everything that reads the index agrees and can say how the file was read.
The rules are in `dataanalix_engine` (`reading`, `layout`, `amounts`, `across`).
"""

import datetime as dt
import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from itertools import chain, islice, zip_longest
from pathlib import Path

from dataanalix_engine import across, amounts, layout, names
from dataanalix_engine import values as types
from dataanalix_engine.letters import same, words
from dataanalix_engine.reading import Judge, Reading

from app.errors import FileRejected
from app.preview import together, unfold
from app.preview.readers import MAX_SHEETS, Row, Sheet, open_sheets
from app.preview.together import MAX_WRITTEN
from app.uploads import validation

# Part of the name of an index: one made by other rules is never used again.
VERSION = "6"
BATCH = 2000
# The last rows of a sheet, where a total and the signatures under it are found.
TAIL = 10
# About how many rows with a total's label are kept aside until the whole sheet is known, and how
# many number columns have sums that they are compared with.
MAX_HELD = 5000
MAX_SUMMED = 20
MAX_ABOUT = 200  # cells of a title that are looked at
MAX_TOTALS = 50  # and rows with a total
# A column with more different texts than this holds remarks or people, not kinds of something.
MAX_NAMES = 5000
MAX_NAMED = 40  # so many columns of kinds are looked at
SHEET_COLUMN = "Varaq / Sheet"
_SEPARATOR = "\x1f"
NUMBERS = ("integer", "decimal")

Line = tuple[int, Row, str]  # position after the header, cells, and the text that is searched


def build(
    source: Path,
    file_format: str,
    target: Path,
    *,
    standard: bool = False,
    name: str = "",
    sent: dt.date | None = None,
) -> dict:
    """Writes the index to `target` and returns what it learned about each sheet. A `standard`
    file is one this product wrote, a cleaned copy: its cells are taken exactly as they are. The
    `name` of the file and the day it was `sent` may tell of which month its days are."""
    with closing(sqlite3.connect(target)) as db:
        db.executescript("pragma journal_mode=off; pragma synchronous=off;")
        sheets, around = [], []
        with open_sheets(source, file_format) as opened:
            for number, sheet in enumerate(opened):
                table = _Table(db, number, sheet, standard)
                sheets.append(table.load())
                around.append(table.around)
        if not sheets:
            raise FileRejected("empty_file")
        for about in around:
            about.about.append(across.without_date(name))
        unfold.unfold(db, sheets, around, sent)
        _join_alike(db, sheets)
        for number, info in enumerate(sheets):
            _find_money(db, f"sheet{number}", info)
            _find_same(db, f"sheet{number}", info)
        db.execute("create table meta (sheets text)")
        db.execute("insert into meta values (?)", (json.dumps(sheets),))
        db.commit()
    return {"sheets": sheets}


class _Table:
    """One sheet on its way into the table `sheet{number}`."""

    def __init__(self, db: sqlite3.Connection, number: int, sheet: Sheet, standard: bool):
        self.db, self.sheet, self.standard = db, sheet, standard
        self.table = f"sheet{number}"  # our own names only: nothing from the file reaches SQL text
        self.comma = sheet.delimiter not in (None, ",")
        self.names: list[str] = []
        self.judges: list[Judge] = []
        self.days: frozenset[int] = frozenset()  # columns of days that stand side by side
        self.of_days = Judge(self.comma, counted=True)  # all their cells
        self.notes: list[dict] = []
        self.unjudged = 0  # rows labelled like totals that were too many to look at
        self.count = 0
        self.around = unfold.Around([str(sheet.name)])

    def load(self) -> dict:
        header, rows = self._header()
        if not self.standard and (run := across.find(header)):
            self.days = frozenset(run.columns)
        self.db.execute(f"create table {self.table} (n integer primary key, search text)")
        self._widen(len(header), header)
        held: list[Line] = []
        tail: list[Line] = []
        while batch := [(n, cells, _search(cells)) for n, cells in islice(rows, BATCH)]:
            tail += batch
            self._keep(self._ordinary(tail[:-TAIL], held))
            tail = tail[-TAIL:]
        self._keep(self._ordinary(tail, held, end=True))
        self._settle(held)
        columns = self._standardise()
        self._carry_date(columns)
        info = {"name": self.sheet.name, "rows": self.count, "columns": columns}
        info["comma"] = self.comma
        if self.sheet.delimiter:  # CSV only: a cleaned copy is written the same way
            info["delimiter"] = self.sheet.delimiter
        if self.notes:
            info["notes"] = self.notes
        return info

    # --- rows ------------------------------------------------------------------------------

    def _header(self) -> tuple[Row, Iterator[tuple[int, Row]]]:
        """The names of the columns, and the rows under them numbered from there."""
        first = list(islice(self.sheet.rows, 1 if self.standard else layout.HEAD_ROWS))
        if not first:
            return [], iter(())
        lines = [cells for _, cells in first]
        at = 0 if self.standard else layout.header_at(lines)
        start, written = first[at]
        header, above, under = written, at, at + 1
        if not self.standard and across.header_at(lines) == at:
            header, above = across.names_at(lines, at)
            under += under < len(lines) and across.is_weekdays(lines[under])
        elif not self.standard:
            under += under < len(lines) and layout.numbers_columns(lines[under])
        if above:
            self._note("title", count=above, written=_first(first[0][1]))
        said = [cell for cells in lines[:at] for cell in cells if not layout.blank(cell)]
        self.around.about += said[:MAX_ABOUT]
        rows = chain(first[under:], self.sheet.rows)
        return header, (
            (n - start, cells) for n, cells in rows if self.standard or cells != written
        )

    def _ordinary(self, lines: list[Line], held: list[Line], end: bool = False) -> list[Line]:
        """The rows of the table. Those that may only add others up go to `held`: any with a
        total's label and, at the end of the sheet, a last row of nothing but numbers and the
        shorter rows under a label, such as payments and signatures."""
        if self.standard:
            return lines
        possible, labelled = [], []
        if layout.may_be_total("\n".join(search for _, _, search in lines)):
            possible = [at for at, line in enumerate(lines) if layout.may_be_total(line[2])]
            if len(held) >= MAX_HELD:
                self.unjudged += len(possible)
                possible = []
            labelled = [at for at in possible if layout.label_of(lines[at][1]) is not None]
        if end:
            filled = [sum(not layout.blank(cell) for cell in cells) for _, cells, _ in lines]
            after = labelled[0] if labelled else len(lines)
            aside = {at for at in range(after, len(lines)) if filled[at] < max(filled)}
            aside.update(labelled)
            if lines and layout.only_values(lines[-1][1]):
                aside.add(len(lines) - 1)
        elif not labelled:
            return lines
        else:
            aside = set(labelled)
        held += [line for at, line in enumerate(lines) if at in aside]
        return [line for at, line in enumerate(lines) if at not in aside]

    def _keep(self, lines: list[Line]) -> None:
        if not lines:
            return
        self._widen(max(len(cells) for _, cells, _ in lines))
        columns = zip_longest(*(cells for _, cells, _ in lines))
        for at, (judge, cells) in enumerate(zip(self.judges, columns, strict=False)):
            judge.add(cells)
            if at in self.days:
                self.of_days.add(cells)
        width = len(self.judges)
        into, marks = "".join(f", c{i}" for i in range(width)), ", ?" * width
        self.db.executemany(
            f"insert into {self.table} (n, search{into}) values (?, ?{marks})",
            [(n, search, *cells, *[None] * (width - len(cells))) for n, cells, search in lines],
        )
        self.count += len(lines)

    def _widen(self, width: int, header: Row = ()) -> None:
        if width > validation.MAX_COLUMNS:
            raise FileRejected("too_many_columns")
        while len(self.judges) < width:
            at = len(self.judges)
            self.db.execute(f"alter table {self.table} add column c{at} text")
            name = (header[at] or "") if at < len(header) else ""
            self.names.append(str(name))
            kind = names.number_kind(name)
            self.judges.append(Judge(self.comma, kind, counted=at in self.days))

    def _judge(self, at: int) -> Judge:
        """Who says how the cells of a column are read. Days side by side are one column of
        numbers in truth: one word in a short table makes no text of a day."""
        whole = at in self.days and self.of_days.is_number
        return self.of_days if whole else self.judges[at]

    # --- total rows ------------------------------------------------------------------------

    def _settle(self, held: list[Line]) -> None:
        """Decides about the rows kept aside, now that the others are known."""
        if not self.count:
            goods = layout.goods_among([cells for _, cells, _ in held])
            self._keep([held[at] for at in goods])
            held = [line for at, line in enumerate(held) if at not in goods]
        verdicts, numbers = [(layout.ROW, None)] * len(held), {}
        if held and self.count:
            sheet = self._around(held)
            verdicts = layout.judge_totals([cells for _, cells, _ in held], sheet)
            numbers = sheet.numbers
        kept, left_out, doubts = [], [], []
        for line, (verdict, agrees) in zip(held, verdicts, strict=True):
            if verdict == layout.TOTAL:
                left_out.append((line, agrees))
                if len(self.around.totals) < MAX_TOTALS:
                    self.around.totals.append(
                        {at: number for at, cell in enumerate(line[1])
                         if cell and at in numbers and (number := numbers[at](cell))}
                    )  # fmt: skip
                continue
            kept.append(line)
            if verdict == layout.DOUBT:
                doubts.append(line)
        self._keep(kept)
        if left_out:
            known = [agrees for _, agrees in left_out if agrees is not None]
            agrees = all(known) if known else None
            (row, cells, _), _ = left_out[0]
            self._note("totals", count=len(left_out), row=row, written=_first(cells),
                       agrees=agrees, sure=agrees is not False)  # fmt: skip
        unjudged = self.unjudged if left_out else 0
        if doubts or unjudged:
            row, cells, _ = doubts[0] if doubts else held[-1]
            self._note("maybe_total", count=len(doubts) + unjudged, row=row,
                       written=_first(cells), sure=False)  # fmt: skip

    def _around(self, held: list[Line]) -> layout.Around:
        numbers, sums = {}, []
        for at in range(len(self.judges)):
            seen = self._judge(at)
            # The total may be the only number of its column that is long enough to have marks.
            judge = seen.having_seen(cells[at] for _, cells, _ in held if at < len(cells))
            if judge.reading() is None and judge.type not in NUMBERS:
                judge = seen
            reading, cell = judge.reading(), f"c{at}"
            if reading and reading.kind == "number":
                self._define(at, reading)
                numbers[at] = lambda cell, r=reading: types.number_key(r.standard(cell), self.comma)
                cell = f"std{at}(c{at})"
            elif judge.type in NUMBERS or judge.is_number:
                numbers[at] = lambda cell: types.number_key(cell, self.comma)
            else:
                continue
            sums.append(f"total(cast(replace({cell}, ',', '.') as real))")
        summed = list(numbers)[:MAX_SUMMED]
        positions = [n for n, _, _ in held]
        pieces = []
        for after, before in zip([-1, *positions], [*positions, 1 << 62], strict=True):
            rows, *found = self.db.execute(
                f"select {', '.join(['count(*)', *sums[:MAX_SUMMED]])} from {self.table}"
                " where n > ? and n < ?",
                (after, before),
            ).fetchone()
            pieces.append(layout.Piece(rows, dict(zip(summed, found, strict=True))))
        cells = ", ".join(f"count(nullif(trim(c{at}), ''))" for at in range(len(self.judges)))
        filled = self.db.execute(f"select {cells} from {self.table}").fetchone()
        usual = {at for at, n in enumerate(filled) if n >= layout.USUAL * self.count}

        def names_in(at: int, column: int) -> set[str]:
            found = self.db.execute(
                f"select distinct c{column:d} from {self.table} where n > ? and n < ?",
                (positions[at - 1] if at else -1, positions[at]),
            )
            return {" ".join(words(text)) for (text,) in found if text}

        def seen(column: int, text: str) -> bool:
            query = f"select 1 from {self.table} where c{column:d} = ? limit 1"
            return self.db.execute(query, (text,)).fetchone() is not None

        kinds = {at: names.number_kind(self.names[at]) for at in numbers}
        return layout.Around(pieces, numbers, kinds, usual, names_in, seen)

    # --- cells -----------------------------------------------------------------------------

    def _standardise(self) -> list[dict]:
        """Rewrites the cells of loosely written columns, and says what was concluded."""
        found: dict[int, Reading] = {}
        kinds = [judge.type for judge in self.judges]
        judges = [self._judge(at) for at in range(len(self.judges))]
        for at, judge in enumerate(judges):
            reading = None if self.standard else judge.reading()
            if reading and reading.kind != "unclear":
                found[at] = reading
        for at, reading in found.items():
            self._define(at, reading)
        for start in range(0, len(found), 100):  # SQLite limits how long one expression may be
            some = list(found)[start : start + 100]
            cells = [f"c{at} = std{at}(c{at})" for at in some]
            # What was written stays searchable beside what was read.
            search = "".join(f" || char(31) || ifnull(std{at}(c{at}), '')" for at in some)
            self.db.execute(f"update {self.table} set {', '.join(cells)}, search = search{search}")
        told = set()
        for at, judge in enumerate(judges):
            reading = None if self.standard else judge.reading()
            if at in found:
                detector = types.Detector(self.comma)
                for (value,) in self.db.execute(f"select c{at} from {self.table}"):
                    detector.add(value)
                kinds[at] = detector.result
            if reading and id(judge) not in told:  # once for all the days
                told.add(id(judge))
                read = reading.standard(reading.written)
                self._note(reading.kind, column=at, written=reading.written, read=read,
                           sure=reading.sure)  # fmt: skip
            if reading and reading.kind == "unclear":  # so that it is not added up by mistake
                kinds[at] = "text"
            odd = self.judges[at].words
            if not self.standard and kinds[at] == "text" and judge.is_number and odd:
                self._note("not_number", column=at, written=odd[0], count=odd[1], sure=False)
        return [{"name": name, "type": kind} for name, kind in zip(self.names, kinds, strict=True)]

    def _carry_date(self, columns: list[dict]) -> None:
        """Fills the empty cells under a date where a day's sales have it only on their first row,
        as in many cash books, or in cells that were merged. Beside another date, an empty one
        says something: not delivered, not paid."""
        dates = [at for at, column in enumerate(columns) if column["type"] in ("date", "datetime")]
        if self.standard or len(dates) != 1 or columns[dates[0]]["type"] != "date":
            return
        at = dates[0]
        cells = f"select n, c{at} from {self.table} order by n"
        if not layout.once_a_day(types.date_key(cell) for _, cell in self.db.execute(cells)):
            return
        last, empty = None, []
        for n, cell in self.db.execute(cells):
            if layout.blank(cell):
                empty.append((last, n))
            else:
                last = cell
        self.db.executemany(
            f"update {self.table} set c{at} = ?1, search = search || char(31) || ?1 where n = ?2",
            empty,
        )
        self._note("carried", column=at, count=len(empty), sure=False)

    def _define(self, at: int, reading: Reading) -> None:
        """Makes the standard form of one column's cells something SQLite can ask for."""

        def standard(cell: str | None) -> str | None:
            return None if cell is None else reading.standard(cell)

        self.db.create_function(f"std{at}", 1, standard, deterministic=True)

    def _note(self, code: str, *, sure: bool = True, **facts) -> None:
        for key in ("written", "read"):
            if isinstance(facts.get(key), str):
                facts[key] = str(facts[key]).strip()[:MAX_WRITTEN]
        self.notes.append({"code": code, "sure": sure, **facts})


def _search(cells: Row) -> str:
    return _SEPARATOR.join(filter(None, cells)).casefold()


def _first(cells: Row) -> str:
    return next(cell for cell in cells if not layout.blank(cell))


# --- sheets with the same columns --------------------------------------------------------------


def title(sheets: list[dict], number: int) -> str:
    """The name a sheet has in the file, also where its days were written one under another."""
    return str(sheets[sheets[number].get("source", number)]["name"])


def alike(sheets: list[dict], number: int) -> list[int]:
    """The filled sheets with the same columns as this one, itself included, but for a sheet of
    totals and the copy of another. Sheets with days side by side are here by their other form."""

    def shape(info: dict) -> list[str]:
        return [" ".join(words(column["name"])) for column in info["columns"]]

    wanted, titles = shape(sheets[number]), [title(sheets, at) for at in range(len(sheets))]
    return [
        at
        for at, info in enumerate(sheets)
        if info["rows"]
        and not info.keys() & {"sheets", "across"}
        and shape(info) == wanted
        and not names.repeats(titles[at], titles)
    ]


def _join_alike(db: sqlite3.Connection, sheets: list[dict]) -> None:
    """Adds one more sheet with the rows of all that have the same columns: a shop often keeps
    each month on a sheet of its own. Which sheet a row came from is its last column."""
    groups = [alike(sheets, at) for at, info in enumerate(sheets) if info["rows"]]
    group = max(groups, key=len, default=[])
    width = len(sheets[group[0]]["columns"]) if group else 0
    if len(group) < 2 or len(sheets) >= MAX_SHEETS or width + 1 >= validation.MAX_COLUMNS:
        return
    table, cells = f"sheet{len(sheets)}", [f"c{at}" for at in range(width + 1)]
    db.execute(f"create table {table} (n integer primary key, search, {', '.join(cells)})")
    before = 0
    for at in group:
        name = title(sheets, at)
        db.execute(
            f"insert into {table} select n + ?, search || char(31) || ?,"
            f" {', '.join(cells[:-1])}, ? from sheet{at}",
            (before, name.casefold(), name),
        )
        before = db.execute(f"select max(n) from {table}").fetchone()[0]
    titles = [title(sheets, at)[:MAX_WRITTEN] for at in group]
    shown = titles if len(titles) < 4 else [titles[0], "…", titles[-1]]
    columns = [
        {
            "name": alike_ones[0]["name"],
            "type": together.kind([column["type"] for column in alike_ones]),
        }
        for alike_ones in zip(*(sheets[at]["columns"] for at in group), strict=True)
    ]
    parts = [sheets[at] for at in group]
    unfolded = {
        "each": parts[0].get("each"),
        "proven": all(part.get("proven") for part in parts),
    }
    sheets.append(
        (unfolded if any("each" in part for part in parts) else {})
        | {
            "name": " + ".join(shown),
            "rows": sum(sheets[at]["rows"] for at in group),
            "columns": [*columns, {"name": SHEET_COLUMN, "type": "text"}],
            "comma": False,
            "sheets": group,
            "periods": names.are_periods(titles),
            "notes": [
                {"code": "joined", "sure": True, "count": len(group), "names": titles[:12]},
                *together.notes([sheets[at].get("notes", []) for at in group]),
            ],
        }
    )


# --- the money of a sale -----------------------------------------------------------------------


def _find_money(db: sqlite3.Connection, table: str, info: dict) -> None:
    """Notes which columns are shown by their numbers to be the money of a sale. When there is a
    price and a quantity but no column for their product, adds one, the last of the sheet. So it
    does when the money's own column has a few words among its numbers ("qarz"): the numbers of
    it."""
    columns, comma, odd, mostly = info["columns"], info["comma"], odd_numbers(info), _mostly(info)
    kinds = amounts.kinds(mostly)
    if not info["rows"] or not kinds:
        return
    cells = ", ".join(f"c{at}" for at in kinds)
    rows = [
        {
            at: float(number)
            for at, cell in zip(kinds, found, strict=True)
            if (number := types.number_key(cell, comma)) is not None
        }
        for found in db.execute(f"select {cells} from {table} order by n limit {amounts.SAMPLE}")
    ]
    shown = amounts.proven(mostly, rows)
    if clean := [at for at in shown if at not in odd]:
        info["money"] = clean
    if len(columns) >= validation.MAX_COLUMNS or "across" in info:
        return
    chosen = amounts.choose(mostly, shown, unread=_unclear(info)).at
    if chosen in odd:
        name = f"{columns[chosen]['name'].strip()} (123)"
        _add_column(db, table, info, name, [chosen], lambda cell: _number_of(cell, comma))
        if chosen in shown:
            info["money"] = [info["made"], *clean]
        return
    pair = amounts.price_and_quantity(mostly)
    if shown or names.AMOUNT in kinds.values() or pair is None:
        return
    if any(_guessed(note) for note in info.get("notes", []) if note.get("column") in pair):
        return
    parts = [columns[at]["name"] for at in pair]
    name = " × ".join(part.strip() for part in parts)
    _add_column(db, table, info, name, list(pair), lambda p, q: amounts.product(p, q, comma))
    info.setdefault("notes", []).append(
        {
            "code": "multiplied",
            "sure": info.get("proven", False),
            "column": info["made"],
            "names": parts,
        }
    )


def _add_column(db: sqlite3.Connection, table: str, info: dict, name: str, of: list[int], rule):
    """One more column, worked out from the cells of the columns `of`."""
    at, detector = len(info["columns"]), types.Detector(info["comma"])
    db.create_function("made", len(of), rule, deterministic=True)
    db.execute(f"alter table {table} add column c{at} text")
    db.execute(f"update {table} set c{at} = made({', '.join(f'c{column:d}' for column in of)})")
    for (value,) in db.execute(f"select c{at} from {table}"):
        detector.add(value)
    info["columns"].append({"name": name, "type": detector.result})
    info["made"], info["made_of"] = at, of


def _number_of(cell: str | None, comma: bool) -> str | None:
    return cell if cell and types.number_key(cell, comma) is not None else None


def odd_numbers(info: dict) -> set[int]:
    """The columns of numbers with a few words among them, which makes them text."""
    return {note["column"] for note in info.get("notes", ()) if note["code"] == "not_number"}


def _mostly(info: dict) -> list[dict]:
    """The file's own columns, as if there were no such words."""
    odd = odd_numbers(info)
    return [
        column | {"type": "decimal"} if at in odd else column
        for at, column in enumerate(own_columns(info))
    ]


def _guessed(note: dict) -> bool:
    """Whether "5.565" was taken for 5.565 though it may be 5565: too wide a guess to multiply."""
    if note["code"] != "number" or note["sure"]:
        return False
    return note["written"].replace(",", ".") == note["read"].replace(",", ".")


# --- one name written in several ways ----------------------------------------------------------


def _find_same(db: sqlite3.Connection, table: str, info: dict) -> None:
    """Notes which texts of a column are one name: "Non", "non" and "NON " are one kind of bread.
    The cells stay as they are in the file. What is calculated reads the commonest of them, kept
    in a column beside."""
    odd, found = odd_numbers(info), {}
    kinds_of_something = [
        at
        for at, column in enumerate(own_columns(info))
        if column["type"] == "text"
        and at not in odd
        and names.number_kind(column["name"]) != names.CODE
    ]
    for at in kinds_of_something[:MAX_NAMED]:
        some = f"select c{at} from {table} limit {MAX_NAMES * 10}"
        few = f"select count(distinct c{at}) from ({some})"
        if db.execute(few).fetchone()[0] > MAX_NAMES:
            continue
        cells = db.execute(
            f"select c{at}, count(*), min(n) from {table} group by c{at} limit {MAX_NAMES + 1}"
        ).fetchall()
        if len(cells) > MAX_NAMES:
            continue
        written: dict[str, list[tuple[str, int, int]]] = {}
        for text, count, first in cells:
            if text and not text.isspace():
                written.setdefault(same(text), []).append((text, count, first))
        read, told = {}, []
        for ways in written.values():
            if len(ways) < 2:
                continue
            commonest = min(ways, key=lambda way: (-way[1], way[2]))[0]
            shown = " ".join(commonest.split())
            read |= {text: shown for text, _, _ in ways if text != shown}
            told += [  # a space too many is nothing to tell about
                (count, tidy, shown)
                for text, count, _ in ways
                if (tidy := " ".join(text.split())) != shown
            ]
        if read:
            found[at] = read
        if told:
            _, text, shown = max(told)
            info.setdefault("notes", []).append(
                {"code": "spelling", "sure": True, "column": at, "written": text[:MAX_WRITTEN],
                 "read": shown[:MAX_WRITTEN], "count": sum(count for count, _, _ in told)}
            )  # fmt: skip
    if not found:
        return
    for at, read in found.items():
        db.create_function(f"one{at}", 1, _reader(read), deterministic=True)
        db.execute(f"alter table {table} add column one{at} text")
    db.execute(f"update {table} set {', '.join(f'one{at} = one{at}(c{at})' for at in found)}")
    info["same"] = {str(at): read for at, read in found.items()}


def _reader(read: dict[str, str]):
    return lambda text: read.get(text, text)


# --- reading an index --------------------------------------------------------------------------


def read_meta(path: Path) -> list[dict]:
    with closing(open_readonly(path)) as db:
        return json.loads(db.execute("select sheets from meta").fetchone()[0])


def own_columns(info: dict) -> list[dict]:
    """The columns of the file itself, without one that was calculated."""
    return info["columns"][: info.get("made")]


def money(info: dict) -> amounts.Choice:
    """The column of a sheet that holds the money of its sales, as far as can be told. Where the
    days stand side by side it is in no one column, and a price beside them is not it."""
    known, unread = info.get("money", ()), _unclear(info)
    if "across" in info and not known:
        return amounts.Choice(None, False)
    if info.get("proven") and "made" in info:  # the file's own totals agree with it
        return amounts.Choice(info["made"], True)
    if len(info.get("made_of", ())) == 1 and not known:  # the numbers of the likeliest column
        return amounts.Choice(info["made"], amounts.choose(_mostly(info), unread=unread).sure)
    unread |= odd_numbers(info) - set(info.get("made_of", ()))
    columns = info["columns"]
    if "each" in info:  # the price of one piece is not what a day of them came to
        kinds = [names.number_kind(column["name"]) for column in columns]
        columns = [
            column | {"type": "text" if kind == names.PRICE else column["type"]}
            for column, kind in zip(columns, kinds, strict=True)
        ]
    return amounts.choose(columns, known, info.get("made"), unread)


def _unclear(info: dict) -> set[int]:
    """The columns whose numbers can be read in two ways, and were left as text."""
    return {note["column"] for note in info.get("notes", ()) if note["code"] == "unclear"}


def read_page(
    path: Path,
    sheet: int,
    info: dict,
    *,
    offset: int,
    limit: int,
    search: str,
    sort: int | None,
    descending: bool,
    max_cell: int,
) -> tuple[list[dict], int]:
    """One page of rows, and how many rows match. `sheet` and `sort` are checked integers."""
    table, width = f"sheet{sheet:d}", len(info["columns"])
    where, values = "", []
    if search:
        where, values = "where instr(search, ?) > 0", [search.casefold()]

    order = "n"
    with closing(open_readonly(path)) as db:
        if sort is not None:
            key = _sort_expression(f"c{sort:d}", info["columns"][sort]["type"], info["comma"])
            db.create_function("casefold", 1, types.text_key, deterministic=True)
            direction = "desc" if descending else "asc"
            # Empty cells come last in both directions.
            order = f"{key} {direction} nulls last, n"

        total = info["rows"]
        if search:
            total = db.execute(f"select count(*) from {table} {where}", values).fetchone()[0]
        columns = "".join(f", substr(c{i}, 1, {max_cell + 1:d})" for i in range(width))
        rows = db.execute(
            f"select n{columns} from {table} {where} order by {order} limit ? offset ?",
            [*values, limit, offset],
        ).fetchall()

    def shorten(value):
        return value if value is None or len(value) <= max_cell else value[:max_cell] + "…"

    return [{"n": row[0], "values": [shorten(v) for v in row[1:]]} for row in rows], total


def _sort_expression(column: str, kind: str, comma: bool) -> str:
    """Every filled cell of a typed column is known to fit its type, so SQLite can convert
    them itself, which is several times faster than asking Python for each row."""
    filled = f"nullif(trim({column}, ' ' || char(9, 10, 13)), '')"
    if kind == "integer":
        return f"cast({filled} as integer)"
    if kind == "decimal":
        return f"cast({f"replace({filled}, ',', '.')" if comma else filled} as real)"
    if kind in ("date", "datetime"):  # to year-month-day, which sorts as text
        return (
            f"case when substr({filled}, 3, 1) = '.' then substr({filled}, 7, 4) || "
            f"substr({filled}, 4, 2) || substr({filled}, 1, 2) || substr({filled}, 11) "
            f"else replace(replace({filled}, '-', ''), 'T', ' ') end"
        )
    if kind == "boolean":
        return f"lower({filled})"
    return f"casefold({column})"


def open_readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
