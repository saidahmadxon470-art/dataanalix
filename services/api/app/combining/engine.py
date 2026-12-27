"""Makes one table from several files: rows one under another, or columns looked up by a name.

It works on the preview indexes, which are only read, in a throwaway SQLite file. Nothing is
decided in silence: which columns were taken for one, which rows are in two files, which names were
not found and which were found with two different values are all told. A look-up never makes more
rows than there were, so no sum can grow by it.
"""

import csv
import hashlib
import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from dataanalix_engine import cleaning, values
from dataanalix_engine.letters import same, words
from dataanalix_engine.names import CODE, number_kind

from app.dashboard import columns as picking
from app.errors import CombineRejected
from app.preview import index, together
from app.uploads import validation

NUMBERS = ("integer", "decimal")
DATES = ("date", "datetime")
BATCH = 5000
EXAMPLES = 3  # rows shown of each file
SHOWN = 10  # names that were not found
MAX_CELL = 100
# A list names each thing once; a few lines written twice do not make it something else.
MOSTLY_ONCE = 0.9
ENOUGH_FOUND = 0.3
MOST_KINDS = 200_000  # different values of a column that are compared


@dataclass
class Part:
    """One sheet of one file."""

    path: Path
    sheet: int
    name: str
    chosen: dict = field(default_factory=dict)  # what the owner set on the desk of this file

    def __post_init__(self):
        sheets = index.read_meta(self.path)
        if self.sheet >= len(sheets) or not sheets[self.sheet]["rows"]:
            raise CombineRejected("combine_empty")
        info = sheets[self.sheet]
        self.sheet_name = str(info["name"] or "")
        # A calculated column follows from the others, and is made again for the new file.
        self.columns = index.own_columns(info)
        self.info = info | {"columns": self.columns}
        self.rows_count = info["rows"]
        chosen = {
            role: at for role, at in self.chosen.items() if at is None or at < len(self.columns)
        }
        self.roles, _ = picking.find(self.info, chosen)

    def rows(self):
        cells = ", ".join(f"c{at:d}" for at in range(len(self.columns)))
        rules = [self._rule(column["type"]) for column in self.columns]
        with closing(index.open_readonly(self.path)) as db:
            for row in db.execute(f"select {cells} from sheet{self.sheet:d} order by n"):
                yield [
                    None if cell is None or not cell.strip() else rule(cell) if rule else cell
                    for rule, cell in zip(rules, row, strict=True)
                ]

    def _rule(self, kind: str):
        """Files write numbers and days in their own ways; the new one has a single way."""
        if kind in DATES:
            return lambda cell: cleaning.convert(cell, "date") or cell
        if kind == "decimal" and self.info["comma"]:
            return lambda cell: cell.strip().replace(",", ".")
        return str.strip if kind in NUMBERS else None


def _name(column: dict) -> str:
    return " ".join(words(column["name"])) or same(column["name"])


# --- rows one under another --------------------------------------------------------------------


def match(parts: list[Part], by_meaning: bool = True) -> list[dict]:
    """The columns of the new table: `{name, type, at: [position in each file or None], by}`."""
    made = [
        {"name": column["name"], "at": [at], "by": "name", "kinds": [column["type"]]}
        for at, column in enumerate(parts[0].columns)
    ]
    for number, part in enumerate(parts[1:], 1):
        free = dict(enumerate(part.columns))

        def put(column: dict, at: int, by: str, number=number, free=free) -> None:
            kind = free.pop(at)["type"]
            column["at"] += [None] * (number - len(column["at"])) + [at]
            column["kinds"].append(kind)
            if by == "meaning":
                column["by"] = by

        def open_ones(number=number) -> list[dict]:
            return [column for column in made if len(column["at"]) <= number]

        for column in open_ones():
            found = [at for at, one in free.items() if _name(one) == _name(column)]
            if found:
                put(column, found[0], "name")
        if by_meaning:
            for role, at in part.roles.items():
                if at not in free:
                    continue
                for column in open_ones():
                    is_same = any(
                        there is not None and parts[n].roles.get(role) == there
                        for n, there in enumerate(column["at"])
                    )
                    kind = together.kind([*column["kinds"], free[at]["type"]])
                    if is_same and (kind != "text" or free[at]["type"] in ("text", "empty")):
                        put(column, at, "meaning")
                        break
        for at in list(free):
            made.append(
                {"name": free[at]["name"], "at": [None] * number, "by": "name", "kinds": []}
            )
            put(made[-1], at, "name")
    for column in made:
        column["at"] += [None] * (len(parts) - len(column["at"]))
        kinds = column.pop("kinds")
        column["type"] = together.kind(kinds)
        # Numbers in one file and words in another cannot be added up together.
        column["mixed"] = column["type"] == "text" and bool(set(kinds) & {*NUMBERS, *DATES})
    return made


def alike(columns: list[dict], parts: list[Part]) -> bool:
    """Whether the files are of one kind: each has at least half of its columns in another."""
    for number, part in enumerate(parts):
        shared = sum(
            column["at"][number] is not None and sum(at is not None for at in column["at"]) > 1
            for column in columns
        )
        if shared < 2 or shared * 2 < len(part.columns):
            return False
    return True


def stack(
    db: sqlite3.Connection, parts: list[Part], *, by_meaning: bool, once: bool | None,
    source_column: str | None,
) -> dict:  # fmt: skip
    """The rows of all the files, in `made`. `once`: rows that a file before had too are left out;
    None decides by how many there are."""
    columns = match(parts, by_meaning)
    names = _apart([column["name"] for column in columns])
    if source_column:
        names = _apart([*names, source_column])
    if len(names) > validation.MAX_COLUMNS:
        raise CombineRejected("combine_too_wide")
    cells = _table(db, "made", len(names), "p integer, digest blob")
    date = next(
        (n for n, column in enumerate(columns) if column["type"] in DATES
         and column["at"][0] is not None and column["at"][0] == parts[0].roles["date"]),
        None,
    )  # fmt: skip
    told = []
    for number, part in enumerate(parts):
        days: list[str] = []

        def rows(number=number, part=part, days=days):
            for row in part.rows():
                line = [None if (at := c["at"][number]) is None else row[at] for c in columns]
                if date is not None and (key := values.date_key(line[date])):
                    days[:] = [min([key, *days[:1]]), max([key, *days[1:]])]
                seen = hashlib.blake2b("\x1f".join(cell or "" for cell in line).encode(),
                                       digest_size=16).digest()  # fmt: skip
                yield [number, seen, *line, *([part.name] if source_column else [])]

        _fill(db, "made", ["p", "digest", *cells], rows())
        told.append(
            {
                "name": part.name,
                "sheet": part.sheet_name,
                "rows": part.rows_count,
                "first": days[0][:10] if days else None,
                "last": days[1][:10] if days else None,
            }
        )
    repeated, likely = _repeated(db, told, None if date is None else cells[date])
    dropped = repeated if (likely if once is None else once) else 0
    if dropped:
        db.execute("delete from made where n in (select n from again)")
    return {
        "mode": "stack",
        "parts": told,
        "columns": [
            {
                "name": name,
                "type": column["type"],
                "by": column["by"],
                "mixed": column["mixed"],
                "names": [
                    None if at is None else str(parts[n].columns[at]["name"])[:80]
                    for n, at in enumerate(column["at"])
                ],
            }
            for name, column in zip(names, columns, strict=False)
        ],
        "alike": alike(columns, parts),
        "repeated": {"rows": repeated, "likely": likely, "dropped": dropped},
        "names": names,
    }


def _repeated(db: sqlite3.Connection, told: list[dict], date: str | None) -> tuple[int, bool]:
    """Rows of a file that a file before it has too, now in the table `again`. The same sale can be
    made twice in one day, so a row counts only beyond what one file has of it by itself."""
    db.executescript(
        """
        create index made_digest on made (digest, p);
        create temp table counts as
          select digest, p, count(*) k from made group by digest, p;
        create temp table shared as
          select digest from counts group by digest having count(*) > 1;
        create temp table again as
          select n, p from (
            select n, p, digest, row_number() over (partition by digest, p order by n) place
            from made where digest in (select digest from shared)
          ) one
          where place <= (select coalesce(max(k), 0) from counts c
                          where c.digest = one.digest and c.p < one.p);
        """
    )
    repeated = db.execute("select count(*) from again").fetchone()[0]
    if not repeated:
        return 0, False
    # Two files that cover the same days and mostly say the same are one export taken twice.
    possible = 0
    for number, part in enumerate(told[1:], 1):
        spans = [(one["first"], one["last"]) for one in told[:number] if one["first"]]
        if date is None or not spans:
            possible += part["rows"]
            continue
        inside = " or ".join(f"substr({date}, 1, 10) between ? and ?" for _ in spans)
        possible += db.execute(
            f"select count(*) from made where p = ? and ({inside})",
            (number, *(day for span in spans for day in span)),
        ).fetchone()[0]
    return repeated, repeated * 2 >= possible


# --- columns looked up by a name ----------------------------------------------------------------


def _kinds(part: Part) -> list[Counter]:
    """The different values of each column that could name something, and how often it is there."""
    found = [Counter() for _ in part.columns]
    could = [
        at
        for at, column in enumerate(part.columns)
        if column["type"] == "text"
        or (column["type"] == "integer" and number_kind(column["name"]) == CODE)
    ]
    for row in part.rows():
        for at in could:
            if row[at] is not None and len(found[at]) <= MOST_KINDS:
                found[at][same(row[at])] += 1
    return [Counter() if len(one) > MOST_KINDS else one for one in found]


def suggest(sales: Part, other: Part) -> tuple[int, int] | None:
    """The column of each file by which rows of the second can be found for the first."""
    here, there = _kinds(sales), _kinds(other)
    best = None
    for right, listed in enumerate(there):
        if len(listed) < 2 or len(listed) < MOSTLY_ONCE * listed.total():
            continue
        for left, used in enumerate(here):
            if not used or (sales.columns[left]["type"] == "text") != (
                other.columns[right]["type"] == "text"
            ):
                continue
            known = [value for value in used if value in listed]
            share = sum(used[value] for value in known) / used.total()
            if len(known) < 2 or share < ENOUGH_FOUND:
                continue
            is_product = sales.roles["product"] == left
            named = _name(sales.columns[left]) == _name(other.columns[right])
            rank = (round(share, 2), is_product, named, -left, -right)
            if best is None or rank > best[0]:
                best = rank, (left, right)
    return best and best[1]


def order(parts: list[Part]) -> tuple[list[int], tuple[int, int] | None]:
    """Which of two files has the sales and which is the list, and the columns that tie them."""
    found = []
    for first, second in ((0, 1), (1, 0)):
        if keys := suggest(parts[first], parts[second]):
            has_days = parts[first].roles["date"] is not None
            found.append(((has_days, parts[first].rows_count, -first), [first, second], keys))
    if not found:
        return [0, 1], None
    _, way, keys = max(found)
    return way, keys


def look_up(
    db: sqlite3.Connection, sales: Part, other: Part, keys: tuple[int, int],
    add: list[int] | None = None,
) -> dict:  # fmt: skip
    """The rows of `sales`, each with the `add` columns of the row of `other` that has its name."""
    left, right = keys
    if left >= len(sales.columns) or right >= len(other.columns):
        raise CombineRejected("combine_bad_column")
    has = {_name(column) for column in sales.columns}
    offered = [at for at in range(len(other.columns)) if at != right]
    if add is None:
        add = [
            at for at in offered
            if _name(other.columns[at]) not in has and other.columns[at]["type"] != "empty"
        ]  # fmt: skip
    if any(at not in offered for at in add):
        raise CombineRejected("combine_bad_column")
    names = _apart([c["name"] for c in sales.columns] + [other.columns[at]["name"] for at in add])
    if len(names) > validation.MAX_COLUMNS:
        raise CombineRejected("combine_too_wide")

    # What each name goes with. Two different values for one name: nobody can tell which is right.
    listed: dict[str, list[str | None]] = {}
    unclear: dict[str, tuple[str, set[int]]] = {}
    for row in other.rows():
        if row[right] is None:
            continue
        name = same(row[right])
        known = listed.setdefault(name, [None] * len(add))
        for n, at in enumerate(add):
            value = row[at]
            if value is None or (name in unclear and n in unclear[name][1]):
                continue
            if known[n] is None:
                known[n] = value
            elif known[n] != value:
                known[n] = None
                unclear.setdefault(name, (row[right], set()))[1].add(n)

    cells = _table(db, "made", len(names), "p integer")
    missing: Counter = Counter()
    written: dict[str, str] = {}
    empty = found = 0

    def rows():
        nonlocal empty, found
        nothing = [None] * len(add)
        for row in sales.rows():
            if row[left] is None:
                empty += 1
                yield [0, *row, *nothing]
                continue
            name = same(row[left])
            if name in listed:
                found += 1
            else:
                missing[name] += 1
                written.setdefault(name, row[left])
            yield [0, *row, *listed.get(name, nothing)]

    _fill(db, "made", ["p", *cells], rows())
    return {
        "mode": "lookup",
        "parts": [
            {"name": part.name, "sheet": part.sheet_name, "rows": part.rows_count,
             "first": None, "last": None}
            for part in (sales, other)
        ],
        "columns": [
            {
                "name": name,
                "type": (sales.columns + [other.columns[at] for at in add])[n]["type"],
                "by": "name",
                "mixed": False,
                "names": [None, name] if n >= len(sales.columns) else [name, None],
            }
            for n, name in enumerate(names)
        ],
        "alike": found > 0,
        "keys": list(keys),
        "add": add,
        "found": {
            "rows": found,
            "empty": empty,
            "missing": missing.total(),
            "missing_names": [written[name][:MAX_CELL] for name, _ in missing.most_common(SHOWN)],
            "missing_count": len(missing),
            "unclear_names": [name[:MAX_CELL] for name, _ in list(unclear.values())[:SHOWN]],
            "unclear_count": len(unclear),
        },
        "names": names,
    }  # fmt: skip


# --- the table being made ------------------------------------------------------------------------


def _table(db: sqlite3.Connection, name: str, width: int, more: str) -> list[str]:
    cells = [f"c{at}" for at in range(width)]  # our own names: nothing from a file reaches SQL text
    db.execute(f"create table {name} (n integer primary key, {more}, {', '.join(cells)})")
    return cells


def _fill(db: sqlite3.Connection, table: str, columns: list[str], rows) -> None:
    marks = ", ".join("?" * len(columns))
    db.executemany(f"insert into {table} ({', '.join(columns)}) values ({marks})", rows)


def _apart(names: list[str]) -> list[str]:
    """Two columns of one name cannot be told apart later: the second becomes "Narxi 2"."""
    used, found = set(), []
    for name in names:
        new, number = name, 2
        while same(new) in used:
            new, number = f"{name} {number}", number + 1
        used.add(same(new))
        found.append(new)
    return found


def combine(parts: list[Part], work: Path, options: dict, output: Path | None = None) -> dict:
    """What the new table would be. With `output` it is also written, as CSV."""
    mode, keys = options.get("mode"), options.get("keys")
    way = options.get("order") or list(range(len(parts)))
    if sorted(way) != list(range(len(parts))):
        raise CombineRejected("combine_bad_column")
    if mode == "lookup" and len(parts) != 2:
        raise CombineRejected("combine_two_files")
    if mode is None:
        is_alike = alike(match(parts, options.get("by_meaning", True)), parts)
        mode = "stack" if is_alike or len(parts) != 2 else "lookup"
        if mode == "lookup" and not keys:
            way, keys = order(parts)
            mode = mode if keys else "stack"
    elif mode == "lookup" and not keys:
        way, keys = order(parts)
        if not keys:
            raise CombineRejected("combine_nothing_common")

    with closing(sqlite3.connect(work)) as db:
        db.executescript("pragma journal_mode=off; pragma synchronous=off;")
        if mode == "lookup":
            sales, other = (parts[at] for at in way)
            made = look_up(db, sales, other, tuple(keys), options.get("add"))
        else:
            made = stack(
                db, parts, by_meaning=options.get("by_meaning", True), once=options.get("once"),
                source_column=options.get("source_column"),
            )  # fmt: skip
        cells = ", ".join(f"c{at}" for at in range(len(made["names"])))
        made["order"] = way
        made["files"] = [
            [{"name": str(c["name"])[:80], "type": c["type"]} for c in part.columns]
            for part in parts
        ]
        made["rows"] = db.execute("select count(*) from made").fetchone()[0]
        made["examples"] = [
            [None if cell is None else cell[:MAX_CELL] for cell in row]
            for (number,) in db.execute("select distinct p from made order by p").fetchall()[:4]
            for row in db.execute(
                f"select {cells} from made where p = ? order by n limit {EXAMPLES}", (number,)
            )
        ]
        if output is not None:
            # With a byte order mark, so that Excel does not misread letters outside English.
            with output.open("w", encoding="utf-8-sig", newline="") as file:
                writer = csv.writer(file, lineterminator="\n")
                writer.writerow(made["names"])
                for row in db.execute(f"select {cells} from made order by n"):
                    writer.writerow(["" if cell is None else cell for cell in row])
    return made
