"""Applies cleaning steps to a copy of a sheet's preview index and measures what changed.

Preview and apply run exactly this, so what was shown is what is saved. Everything happens in a
throwaway SQLite file: memory stays flat, the original index is only read, and the difference is
taken row by row between the two. The rules for single cells are `dataanalix_engine.cleaning`.
"""

import csv
import itertools
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

from dataanalix_engine import cleaning, values

from app.cleaning import gaps
from app.errors import CleanRejected
from app.preview import index

CHANGED_EXAMPLES = 20
REMOVED_EXAMPLES = 10
MAX_CELL = 100


def _blank(column: str) -> str:
    """`is_blank` in SQL. A cell starting with a visible ASCII character cannot be blank, so
    Python is only asked about the rest (several times faster on large files)."""
    return f"case when unicode({column}) between 33 and 127 then 0 else is_blank({column}) end"


class Workspace:
    """One sheet being cleaned: `work` is changed, `original` is what it started as."""

    def __init__(self, db: sqlite3.Connection, table: str, info: dict):
        self.db = db
        self.table = table
        self.names = [column["name"] for column in info["columns"]]
        self.types_before = [column["type"] for column in info["columns"]]
        self.comma = info["comma"]
        self.warnings: set[str] = set()
        for name, function, arguments in (
            ("is_blank", cleaning.is_blank, 1),
            ("is_placeholder", cleaning.is_placeholder, 1),
            ("is_formula", cleaning.looks_like_formula, 1),
        ):
            db.create_function(name, arguments, function, deterministic=True)

    @property
    def width(self) -> int:
        return len(self.names)

    def one(self, query: str, *parameters) -> int:
        return self.db.execute(query, parameters).fetchone()[0] or 0

    def type_of(self, column: int) -> str:
        detector = values.Detector(self.comma)
        for (value,) in self.db.execute(f"select c{column:d} from {self.table}"):
            detector.add(value)
        return detector.result

    def columns(self, chosen: list[int]) -> list[int]:
        """Positions, checked. An empty choice means every column."""
        if any(column >= self.width for column in chosen):
            raise CleanRejected("clean_bad_column")
        return sorted(set(chosen)) or list(range(self.width))

    def rewrite(self, column: int, rule) -> int:
        """Changes the cells of one column for which `rule` gives something else."""
        self.db.create_function(
            "rule", 1, lambda v: v if v is None else rule(v), deterministic=True
        )
        cursor = self.db.execute(
            f"update {self.table} set c{column:d} = rule(c{column:d})"
            f" where c{column:d} is not rule(c{column:d})"
        )
        return cursor.rowcount

    def remove(self, condition: str) -> int:
        return self.db.execute(f"delete from {self.table} where {condition}").rowcount

    def _calculation(self, kind: str, way: str) -> None:
        def result(first: str | None, second: str | None) -> str | None:
            numbers = (values.number_key(v, self.comma) if v else None for v in (first, second))
            value = gaps.calculated(way, *numbers)
            if value is None:
                return None
            text = cleaning.written(value, self.comma)
            # Half a piece among whole ones says that something else is wrong in this row.
            return None if kind == "integer" and not text.lstrip("-").isdigit() else text

        self.db.create_function("result", 2, result, deterministic=True)

    def fillable(self, column: int, kind: str, way: str, first: int, second: int) -> int:
        self._calculation(kind, way)
        return self.one(
            f"select count(*) from {self.table} where {_blank(f'c{column:d}')}"
            f" and result(c{first:d}, c{second:d}) is not null"
        )

    def calculate(self, column: int, kind: str, way: str, first: int, second: int) -> int:
        self._calculation(kind, way)
        result = f"result(c{first:d}, c{second:d})"
        return self.db.execute(
            f"update {self.table} set c{column:d} = {result}"
            f" where {_blank(f'c{column:d}')} and {result} is not null"
        ).rowcount

    def learn(self, column: int, by: int, usual=None) -> None:
        """What each name of `by` goes with in `column`: the one value it ever has, or what
        `usual` makes of its values and how often each is there."""
        self.db.executescript("drop table if exists temp.learned")
        self.db.execute("create table temp.learned (name text primary key, value text)")
        cell, name = f"c{column:d}", f"trim(c{by:d})"
        filled = f"not {_blank(cell)} and not {_blank(f'c{by:d}')}"
        if usual is None:
            self.db.execute(
                f"insert into temp.learned select {name}, min(trim({cell})) from {self.table}"
                f" where {filled} group by {name} having count(distinct trim({cell})) = 1"
            )
            return
        rows = self.db.execute(
            f"select {name}, trim({cell}), count(*) from {self.table} where {filled}"
            f" group by 1, 2 order by 1"
        ).fetchall()
        found = (
            (key, usual([(value, count) for _, value, count in group]))
            for key, group in itertools.groupby(rows, key=lambda row: row[0])
        )
        self.db.executemany(
            "insert into temp.learned values (?, ?)", (pair for pair in found if pair[1])
        )

    def known(self, column: int, by: int) -> int:
        self.learn(column, by)
        return self.one(
            f"select count(*) from {self.table} where {_blank(f'c{column:d}')}"
            f" and trim(c{by:d}) in (select name from temp.learned)"
        )

    def apply_learned(self, column: int, by: int) -> int:
        return self.db.execute(
            f"update {self.table} set c{column:d} ="
            f" (select value from temp.learned where name = trim(c{by:d}))"
            f" where {_blank(f'c{column:d}')} and trim(c{by:d}) in (select name from temp.learned)"
        ).rowcount

    def carry_down(self, column: int) -> int:
        """An empty cell takes the value above it, as in a list that names a branch once."""
        above, changes = None, []
        for n, value in self.db.execute(f"select n, c{column:d} from {self.table} order by n"):
            if not cleaning.is_blank(value):
                above = value
            elif above is not None:
                changes.append((above, n))
        self.db.executemany(f"update {self.table} set c{column:d} = ? where n = ?", changes)
        return len(changes)


def _trim(work: Workspace, step: dict) -> tuple[int, int]:
    collapse = step["collapse_spaces"]
    changed = sum(
        work.rewrite(column, lambda v: cleaning.trim(v, collapse))
        for column in work.columns(step["columns"])
    )
    return changed, 0


def _case(work: Workspace, step: dict) -> tuple[int, int]:
    columns = work.columns(step["columns"])
    if any(work.type_of(column) != "text" for column in columns):
        raise CleanRejected("clean_wrong_type")
    mode = step["mode"]
    return sum(work.rewrite(c, lambda v: cleaning.change_case(v, mode)) for c in columns), 0


def _blank_placeholders(work: Workspace, step: dict) -> tuple[int, int]:
    changed = sum(
        work.rewrite(column, lambda v: "" if cleaning.is_placeholder(v) else v)
        for column in work.columns(step["columns"])
    )
    return changed, 0


def _convert(work: Workspace, step: dict) -> tuple[int, int]:
    [column] = work.columns([step["column"]])
    target, invalid = step["to"], step["invalid"]

    def converted(value: str) -> str | None:
        if cleaning.is_blank(value):
            return value
        return cleaning.convert(value, target, comma=work.comma)

    work.db.create_function("unreadable", 1, lambda v: v is not None and converted(v) is None)
    bad = f"unreadable(c{column:d})"
    removed = changed = 0
    if invalid == "drop":
        removed = work.remove(bad)
    elif invalid == "empty":
        changed = work.db.execute(f"update {work.table} set c{column:d} = '' where {bad}").rowcount
    elif work.one(f"select count(*) from {work.table} where {bad}"):
        work.warnings.add("invalid_kept")

    def rule(value: str) -> str:
        result = converted(value)
        return value if result is None else result

    return changed + work.rewrite(column, rule), removed


def _fill(work: Workspace, step: dict) -> tuple[int, int]:
    [column] = work.columns([step["column"]])
    kind, method = work.type_of(column), step["method"]
    others = work.columns(step["of"]) if step["of"] else []
    if len(others) != {"product": 2, "quotient": 2, "same": 1, "typical": 1}.get(method, 0):
        raise CleanRejected("clean_bad_column")
    if column in others:
        raise CleanRejected("clean_bad_column")
    numeric = kind in gaps.NUMBERS
    if method in ("product", "quotient"):
        if not numeric or any(work.type_of(other) not in gaps.NUMBERS for other in others):
            raise CleanRejected("clean_wrong_type")
        return work.calculate(column, kind, method, *step["of"]), 0
    if method in ("same", "typical"):
        work.learn(column, *others, _usual(work, numeric) if method == "typical" else None)
        changed = work.apply_learned(column, *others)
        return changed, _decimal_now(work, column, kind, changed)
    if method == "previous":
        return work.carry_down(column), 0
    if method == "value":
        value = step["value"]
        if cleaning.is_blank(value):
            raise CleanRejected("clean_bad_value")
        if kind in ("integer", "decimal", "date", "datetime", "boolean"):
            target = {"datetime": "date"}.get(kind, kind)
            value = cleaning.convert(value, target, comma=work.comma)
            if value is None:
                raise CleanRejected("clean_bad_value")
    elif method == "frequent":
        most = work.db.execute(
            f"select c{column:d} from {work.table} where not {_blank(f'c{column:d}')}"
            f" group by 1 order by count(*) desc, min(n) limit 1"
        ).fetchone()
        if most is None:
            raise CleanRejected("clean_bad_value")
        value = most[0]
    else:
        if not numeric:
            raise CleanRejected("clean_wrong_type")
        numbers = (
            (values.number_key(text, work.comma), count)
            for text, count in work.db.execute(
                f"select c{column:d}, count(*) from {work.table}"
                f" where not {_blank(f'c{column:d}')} group by c{column:d}"
            )
        )
        calculate = cleaning.mean if method == "mean" else cleaning.median
        value = calculate(numbers, comma=work.comma)
        if value is None:
            raise CleanRejected("clean_wrong_type")
    changed = work.db.execute(
        f"update {work.table} set c{column:d} = ? where {_blank(f'c{column:d}')}", (value,)
    ).rowcount
    return changed, _decimal_now(work, column, kind, changed)


def _decimal_now(work: Workspace, column: int, kind: str, changed: int) -> int:
    """Warns when whole numbers got a part of one beside them. No row is removed: 0."""
    if changed and kind == "integer" and work.type_of(column) == "decimal":
        work.warnings.add("becomes_decimal")
    return 0


def _usual(work: Workspace, numeric: bool):
    """The value in the middle of the numbers of one name, or the text it has most often."""

    def middle(cells: list[tuple[str, int]]) -> str | None:
        keys = [(values.number_key(text, work.comma), count) for text, count in cells]
        return cleaning.median([pair for pair in keys if pair[0] is not None], comma=work.comma)

    return middle if numeric else lambda cells: max(cells, key=lambda cell: cell[1])[0]


def _drop_missing(work: Workspace, step: dict) -> tuple[int, int]:
    condition = " or ".join(_blank(f"c{c:d}") for c in work.columns(step["columns"]))
    return 0, work.remove(condition)


def _drop_duplicates(work: Workspace, step: dict) -> tuple[int, int]:
    # A short line and an empty field are the same thing when comparing rows.
    every = ", ".join(f"ifnull(c{i:d}, '')" for i in range(work.width))
    keep = f"select min(n) from {work.table} group by {every}"
    return 0, work.remove(f"n not in ({keep})")


STEPS = {
    "trim": _trim,
    "case": _case,
    "blank_placeholders": _blank_placeholders,
    "convert": _convert,
    "fill": _fill,
    "drop_missing": _drop_missing,
    "drop_duplicates": _drop_duplicates,
}


class Outcome:
    def __init__(self, summary: dict, failed_step: int | None = None):
        self.summary = summary
        self.failed_step = failed_step


def clean(source: Path, sheet: int, steps: list[dict], folder: Path, output: Path | None = None):
    """What the steps do to one sheet. With `output`, the cleaned sheet is also written as CSV.

    Raises CleanRejected, with `step` set to the position of the step that cannot be applied.
    """
    sheets = index.read_meta(source)
    if sheet >= len(sheets) or not sheets[sheet]["columns"]:
        raise CleanRejected("clean_bad_column")
    # A calculated column follows from the others, and is made again for the cleaned copy.
    info = sheets[sheet] | {"columns": index.own_columns(sheets[sheet])}
    table = f"sheet{sheet:d}"  # positions only: nothing from the file reaches SQL text

    copy = folder / "work.sqlite"
    shutil.copyfile(source, copy)
    with closing(sqlite3.connect(copy.resolve().as_uri(), uri=True)) as db:
        db.executescript("pragma journal_mode=off; pragma synchronous=off;")
        db.execute("attach database ? as original", (f"{source.resolve().as_uri()}?mode=ro",))
        work = Workspace(db, f"main.{table}", info)
        done = []
        for position, step in enumerate(steps):
            try:
                changed, removed = STEPS[step["op"]](work, step)
            except CleanRejected as exc:
                exc.step = position
                raise
            done.append({"op": step["op"], "cells_changed": changed, "rows_removed": removed})

        # A row with nothing left in it would not be read back from the saved file.
        emptied = work.remove(" and ".join(f"ifnull(c{i:d}, '') = ''" for i in range(work.width)))
        if emptied:
            work.warnings.add("empty_rows_left_out")
        formulas = sum(map(cleaning.looks_like_formula, work.names)) + sum(
            work.one(
                f"select count(*) from {work.table}"
                f" where substr(c{i:d}, 1, 1) in ('=', '+', '-', '@') and is_formula(c{i:d})"
            )
            for i in range(work.width)
        )
        if formulas:
            work.warnings.add("formula_text")
        summary = _compare(work, f"original.{table}", info) | {"steps": done}
        summary["formula_cells"] = formulas
        if output is None:
            types = [column["type_after"] for column in summary["columns"]]
            missing = [column["missing_after"] for column in summary["columns"]]
            summary["gaps"] = gaps.find(work, types, missing, summary["rows_after"])
        else:
            _write(work, output, info)
    return summary


def _compare(work: Workspace, original: str, info: dict) -> dict:
    db, table = work.db, work.table
    rows_before = info["rows"]
    rows_after = work.one(f"select count(*) from {table}")
    pairs = f"{table} w join {original} o using (n)"

    # One pass for all columns: how many rows differ, then how many cells in each column.
    differing = [f"w.c{i:d} is not o.c{i:d}" for i in range(work.width)]
    rows_changed, *changes = _totals(db, [" or ".join(differing), *differing], pairs)
    blanks = [_blank(f"c{i:d}") for i in range(work.width)]
    missing_before = _totals(db, blanks, original)
    missing_after = _totals(db, blanks, table)

    columns, examples = [], []
    for i, name in enumerate(work.names):
        differs, changed = differing[i], changes[i]
        columns.append(
            {
                "index": i,
                "name": name,
                "changed": changed,
                "type_before": work.types_before[i],
                "type_after": work.type_of(i) if changed else work.types_before[i],
                "missing_before": missing_before[i],
                "missing_after": missing_after[i],
            }
        )
        room = CHANGED_EXAMPLES - len(examples)
        if changed and room:
            found = db.execute(
                f"select w.n, o.c{i:d}, w.c{i:d} from {pairs} where {differs} order by w.n limit ?",
                (min(room, 5),),
            )
            examples += [
                {"row": n, "column": i, "before": _short(before), "after": _short(after)}
                for n, before, after in found
            ]

    gone = f"from {original} o where not exists (select 1 from {table} w where w.n = o.n)"
    every = "".join(f", o.c{i:d}" for i in range(work.width))
    removed = [
        {"row": row[0], "values": [_short(value) for value in row[1:]]}
        for row in db.execute(f"select o.n{every} {gone} order by o.n limit {REMOVED_EXAMPLES:d}")
    ]
    return {
        "rows_before": rows_before,
        "rows_after": rows_after,
        "rows_removed": rows_before - rows_after,
        "rows_changed": rows_changed,
        "cells_changed": sum(column["changed"] for column in columns),
        "columns": columns,
        "changed_examples": examples,
        "removed_examples": removed,
        "warnings": sorted(work.warnings),
    }


def _totals(db: sqlite3.Connection, conditions: list[str], source: str) -> list[int]:
    """How many rows of `source` meet each condition, reading it once."""
    found = []
    # SQLite limits the columns of one result, and a table may have a thousand.
    for start in range(0, len(conditions), 500):
        sums = ", ".join(f"sum({c})" for c in conditions[start : start + 500])
        found += [n or 0 for n in db.execute(f"select {sums} from {source}").fetchone()]
    return found


def _write(work: Workspace, output: Path, info: dict) -> None:
    every = ", ".join(f"c{i:d}" for i in range(work.width))
    delimiter = info.get("delimiter") or (";" if info["comma"] else ",")
    # With a byte order mark, so that Excel does not misread letters outside English.
    with output.open("w", encoding="utf-8-sig", newline="") as file:
        # Short line endings: a file near the size limit should not grow past it.
        writer = csv.writer(file, delimiter=delimiter, lineterminator="\n")
        writer.writerow(work.names)
        for row in work.db.execute(f"select {every} from {work.table} order by n"):
            writer.writerow(["" if value is None else value for value in row])


def _short(value: str | None) -> str | None:
    if value is None or len(value) <= MAX_CELL:
        return value
    return value[:MAX_CELL] + "…"
