"""Days that stand side by side, written out one under another as well.

A notebook has a column for each day; whatever counts sales here goes by rows. So a sheet like that
gets one more beside it, with a row for every number under a day: the day, the goods, the price and
the number. Then the desk, the charts, the reports and the assistant all read it as they read any
other. The sheet itself stays as it is in the file. The rules are `dataanalix_engine.across`.
"""

import datetime as dt
import sqlite3
from dataclasses import dataclass, field

from dataanalix_engine import across, amounts, values
from dataanalix_engine.letters import same
from dataanalix_engine.names import AMOUNT, CODE, COST, PRICE, QUANTITY, number_kind

from app.preview import together
from app.preview.readers import MAX_SHEETS

NUMBERS = amounts.NUMBER_TYPES
MAX_ROWS = 500_000  # of a sheet made here
MAX_KEPT = 100  # columns beside the days
MOST = 0.9


@dataclass
class Around:
    """What stands around a table and is not in it."""

    about: list[str] = field(default_factory=list)  # the name of its sheet and file, its title
    totals: list[dict[int, float]] = field(default_factory=list)  # rows left out: their numbers


def unfold(
    db: sqlite3.Connection, sheets: list[dict], around: list[Around], today: dt.date | None
) -> None:
    """Adds a sheet for each whose days stand side by side. `across` of that one is the number of
    the new sheet, or None when none could be made: then nothing in it is taken for the money of
    sales either, as a price beside the days is not."""
    for number, about in enumerate(around):
        info = sheets[number]
        run = _periods(info) if info["rows"] else None
        if run is None:
            continue
        info["across"] = None
        if len(sheets) < MAX_SHEETS and (
            made := _Sheet(db, sheets, number, run).make(about, today)
        ):
            info["across"] = len(sheets)
            sheets.append(made)


def _periods(info: dict) -> across.Run | None:
    """The days, when numbers stand under them, and the rows have no dates of their own."""
    columns, odd = info["columns"], _odd(info)
    if any(column["type"] in ("date", "datetime") for column in columns):
        return None
    run = across.find([column["name"] for column in columns])
    if run is None or (len(run.columns) == 1 and _price(info, run) is None):
        return None
    kinds = [columns[at]["type"] for at in run.columns]
    numbers = sum(kind in NUMBERS or at in odd for at, kind in zip(run.columns, kinds, strict=True))
    empty = kinds.count("empty")
    return run if numbers and numbers + empty >= MOST * len(kinds) else None


def _odd(info: dict) -> set[int]:
    """Columns of numbers with a few words among them."""
    return {note["column"] for note in info.get("notes", ()) if note["code"] == "not_number"}


def _price(info: dict, run: across.Run) -> int | None:
    """The one column that holds what an item is sold for."""
    odd = _odd(info)
    known = [
        column | {"type": "decimal" if at in odd else column["type"]}
        if at not in run.columns and number_kind(column["name"]) in (PRICE, COST)
        else {"name": "", "type": "text"}
        for at, column in enumerate(info["columns"])
    ]
    pair = amounts.price_and_quantity([*known, {"name": "soni", "type": "integer"}])
    return pair[0] if pair else None


class _Sheet:
    """One sheet with its days one under another, made from the sheet `number`."""

    def __init__(self, db, sheets: list[dict], number: int, run: across.Run):
        self.db, self.sheets, self.number, self.run = db, sheets, number, run
        self.info = sheets[number]
        self.columns = self.info["columns"]
        self.comma = self.info["comma"]
        self.odd = _odd(self.info)
        self.price = _price(self.info, run)
        db.create_function("num", 1, self._number, deterministic=True)
        db.create_function("folded", 1, lambda text: text and text.casefold(), deterministic=True)

    def _number(self, cell: str | None) -> float | None:
        return values.number_key(cell, self.comma)

    def make(self, around: Around, today: dt.date | None) -> dict | None:
        run, columns = self.run, self.columns
        unclear = {n["column"] for n in self.info.get("notes", ()) if n["code"] == "unclear"}
        kept, sums = self._beside()
        if run.twice or unclear & {*run.columns, self.price} or len(kept) > MAX_KEPT:
            return None
        cells = ", ".join(f"total(num(c{at}) <> 0)" for at in run.columns)
        filled = self.db.execute(f"select {cells} from sheet{self.number}").fetchone()
        if not 0 < sum(filled) <= MAX_ROWS:
            return None
        lines = self._lines(kept, sums)
        totals = [
            [total.get(at, 0) for at in run.columns]
            for total in around.totals
            if any(total.get(at) for at in run.columns)
        ]
        meaning = across.understand(
            lines, [columns[at]["name"] for at in sums], totals, around.about
        )
        if len(run.columns) == 1 and meaning.kind is None:
            return None
        goods = {line.n for line in lines if any(line.numbers)} - set(meaning.money_of)
        in_money = bool(meaning.money_of) and goods <= set(meaning.money_of.values())
        when, sure = across.dates(run, around.about, [some > 0 for some in filled], today)
        names = [column["name"] for at, column in enumerate(columns) if at not in run.columns]
        called = across.called(names, run.each, when is not None, meaning.kind)
        written = [
            str(columns[at]["name"]).strip() if day is None else day.strftime("%d.%m.%Y")
            for at, day in zip(run.columns, when or [None] * len(run.columns), strict=True)
        ]
        if when is None and run.each == across.DAY:  # so that they sort: 01, 02, ... 10
            written = [f"{int(name):02d}" if name.isdecimal() else name for name in written]
        rows = self._write(kept, filled, written, meaning.money_of, in_money)

        kinds = together.kind([self._kind(at) for at in run.columns])
        new = [{"name": called.when, "type": "text" if when is None else "date"}]
        new += [dict(columns[at]) for at in kept]
        new.append({"name": called.number, "type": kinds})
        if in_money:
            of = across.called(names, run.each, when is not None, AMOUNT)
            new.append({"name": of.number, "type": kinds})
        name = str(self.info["name"]).strip()
        shown = [text for text, some in zip(written, filled, strict=True) if some]
        return {
            "name": f"{name} ({called.sheet})" if name else called.sheet.capitalize(),
            "rows": rows,
            "columns": new,
            "comma": self.comma,
            "source": self.number,
            "each": run.each,  # what one row is a part of, so its rows are no sales to be counted
            "proven": meaning.sure and meaning.kind == QUANTITY,
            "notes": [
                {"code": "unfolded", "sure": sure, "count": len(shown),
                 "written": shown[0], "read": shown[-1]},
                *self._notes(kept, meaning, totals, lines),
            ],
        }  # fmt: skip

    def _beside(self) -> tuple[list[int], list[int]]:
        """The columns that are the same on every day, and the numbers that are not: they add the
        days up, or tell what is left, and would be counted again with each day."""
        kept, sums, codes = [], [], []
        for at, column in enumerate(self.columns):
            if at in self.run.columns or column["type"] == "empty":
                continue
            kind = number_kind(column["name"])
            if column["type"] not in NUMBERS and at not in self.odd:
                kept.append(at)
            elif kind in (PRICE, COST):
                kept.append(at)
            else:
                (codes if kind == CODE else sums).append(at)
        # "№" is not needed beside a name; an article number may be all the name there is.
        named = any(self.columns[at]["type"] == "text" and at not in self.odd for at in kept)
        return kept if named else sorted(kept + codes), sums

    def _kind(self, at: int) -> str:
        return "decimal" if at in self.odd else self.columns[at]["type"]

    def _lines(self, kept: list[int], sums: list[int]) -> list[across.Line]:
        """The rows as the rules read them. A longer sheet than people keep by hand is judged by
        its beginning."""
        texts = [at for at in kept if self.columns[at]["type"] == "text" and at not in self.odd]
        table = f"sheet{self.number}"
        name = None
        if texts:
            count = ", ".join(f"count(distinct c{at})" for at in texts)
            found = self.db.execute(f"select {count} from {table}").fetchone()
            name = texts[found.index(max(found))]
        days = [f"num(c{at})" for at in (*self.run.columns, *sums)]
        cells = ", ".join([
            "n", "null" if name is None else f"c{name}",
            "null" if self.price is None else f"num(c{self.price})", *days,
        ])  # fmt: skip
        width = len(self.run.columns)
        return [
            across.Line(
                n, same(text or ""), price,
                tuple(number or 0 for number in found[:width]),
                tuple(number or 0 for number in found[width:]),
            )
            for n, text, price, *found in self.db.execute(
                f"select {cells} from {table} order by n limit {across.LONGEST + 1}"
            )
        ]  # fmt: skip

    def _write(self, kept, filled, written, money_of: dict[int, int], in_money: bool) -> int:
        """Fills the table day by day, and says how many rows it has."""
        source, table = f"sheet{self.number}", f"sheet{len(self.sheets)}"
        width = len(kept) + 2 + in_money
        cells = ", ".join(f"c{at}" for at in range(width))
        self.db.execute(f"create table {table} (n integer primary key, search, {cells})")
        self.db.execute("create temp table if not exists repeats (n integer primary key, of)")
        self.db.execute("delete from repeats")
        self.db.executemany("insert into repeats values (?, ?)", money_of.items())
        step = self.db.execute(f"select max(n) + 1 from {source}").fetchone()[0]
        beside = "".join(f", s.c{at}" for at in kept)
        search = "".join(f" || char(31) || ifnull(s.c{at}, '')" for at in kept)
        # The same good in money is the row that repeats it.
        joined = f" left join repeats r on r.of = s.n left join {source} m on m.n = r.n"
        for order, at in enumerate(self.run.columns):
            if not filled[order]:
                continue
            money = f", m.c{at}" if in_money else ""
            self.db.execute(
                f"insert or ignore into {table}"
                f" select ?1 + s.n, folded(?2{search} || char(31) || s.c{at}), ?2{beside},"
                f" s.c{at}{money} from {source} s{joined if in_money else ''}"
                f" where num(s.c{at}) <> 0 and s.n not in (select n from repeats)",
                (order * step, written[order]),
            )
        return self.db.execute(f"select count(*) from {table}").fetchone()[0]

    def _notes(self, kept, meaning: across.Meaning, totals, lines) -> list[dict]:
        """What was concluded about the sheet, where it is still so, and about its rows."""
        place = {at: new for new, at in enumerate(kept, start=1)}
        number = len(kept) + 1
        told, under, words = [], [], []
        if not meaning.sure:
            told.append({"code": "taken_as", "sure": False, "column": number})
        for note in self.info.get("notes", ()):
            at = note.get("column")
            if at is None or at in place:
                told.append(note if at is None else note | {"column": place[at]})
            elif at in self.run.columns:
                if note["code"] == "not_number":
                    words.append(note)
                else:
                    under.append([note | {"column": number}])
        goods = [line for line in lines if line.n not in meaning.money_of]
        for note in told:
            # What the days came to in money is no sum of pieces, and right all the same.
            if note.get("agrees") is False and totals and all(
                across.adds_up(goods, total) for total in totals
            ):  # fmt: skip
                note |= {"agrees": True, "sure": True}
        if meaning.money_of:
            row = min(meaning.money_of)
            told.append({"code": "repeated", "sure": True, "count": len(meaning.money_of),
                         "row": row})  # fmt: skip
        if words:
            told.append({"code": "skipped", "sure": False, "written": words[0]["written"],
                         "count": sum(note["count"] for note in words)})  # fmt: skip
        return told + together.notes(under)
