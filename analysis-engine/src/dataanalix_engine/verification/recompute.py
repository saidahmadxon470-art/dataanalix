"""Second, independent calculation of a stored result, straight from the file's cells.

Reading a cell and choosing which rows a filter keeps follow the engine's own conventions (the
engine's `parse`, `compile_filters` and `period_key` are used on purpose: "what counts as a
number or a date" is a convention, and both sides must share it). Everything that is calculated
(counts, sums, medians, groups, ranks, periods, correlations, histograms) is done here again in
plain Python, without NumPy, pandas or DuckDB, and compared with what the engine stored.
"""

import datetime as dt
import math
import time
from collections import Counter

from dataanalix_engine.analytics.loading import (
    DOMINANT_SHARE,
    compile_filters,
    is_missing,
    parse,
    period_key,
)
from dataanalix_engine.verification import stats

NUMBER, TIME, CATEGORY = "number", "time", "category"
_KINDS = {
    "integer": NUMBER,
    "decimal": NUMBER,
    "date": TIME,
    "datetime": TIME,
    "boolean": CATEGORY,
    "text": CATEGORY,
    "empty": CATEGORY,
}
EXACT = 2**53
BATCH = 20_000
# Distinct cells remembered while reading one column: dates and categories repeat.
REMEMBERED = 100_000
MISMATCHES_SHOWN = 5


class Unsupported(Exception):
    pass


class TooLarge(Exception):
    pass


class TimedOut(Exception):
    pass


def close(actual, expected, rel_tol: float = 1e-9) -> bool:
    if actual is None or expected is None:
        return actual is None and expected is None
    if isinstance(actual, bool) or isinstance(expected, bool):
        return actual == expected
    if isinstance(actual, str) or isinstance(expected, str):
        return actual == expected
    try:
        return math.isclose(float(actual), float(expected), rel_tol=rel_tol, abs_tol=1e-9)
    except (TypeError, ValueError):
        return False


class Part:
    """One thing compared: where it differs (a few places are kept) or why it was not."""

    def __init__(self, name: str):
        self.name = name
        self.bad: list[dict] = []
        self.skipped: str | None = None
        self.compared = 0
        self.extra = 0
        self.imprecise = False

    def _miss(self, path: str, actual, expected) -> None:
        if len(self.bad) < MISMATCHES_SHOWN:
            self.bad.append({"path": path, "expected": expected, "actual": actual})
        else:
            self.extra += 1

    def check(self, path: str, actual, expected) -> None:
        """Numbers, within a tight tolerance (stored values keep 12 significant digits)."""
        self.compared += 1
        big = isinstance(expected, int | float) and abs(expected) >= EXACT
        self.imprecise = self.imprecise or big
        if not close(actual, expected, 1e-6 if big else 1e-9):
            self._miss(path, actual, expected)

    def same(self, path: str, actual, expected) -> None:
        """Exact comparison, for counts, labels and shapes."""
        self.compared += 1
        if actual != expected:
            self._miss(path, actual, expected)

    def outcome(self) -> str:
        if self.skipped:
            return "skipped"
        if self.bad:
            return "failed"
        if self.imprecise:  # numbers this large are not exact on either side: not fully confirmed
            self.skipped = "precision_limited"
            return "skipped"
        return "passed"


class Table:
    """The rows a filter keeps, with only the columns that are needed, as the file's own text."""

    def __init__(self, source, columns, filters, *, max_cells: int, seconds: float):
        tests = compile_filters(source, list(filters))
        self.source = source
        self.needed = sorted(set(columns) | {i for i, _ in tests})
        if source.rows * max(len(self.needed), 1) > max_cells:
            raise TooLarge
        at = {c: p + 1 for p, c in enumerate(self.needed)}
        self.at = {c: p for p, c in enumerate(self.needed)}
        deadline = time.monotonic() + seconds
        self.rows: list[tuple] = []
        for batch in source.batches(self.needed, BATCH):
            if time.monotonic() > deadline:
                raise TimedOut
            self.rows.extend(
                tuple(row[at[c]] for c in self.needed)
                for row in batch
                if all(test(row[at[c]]) for c, test in tests)
            )
        self._typed: dict = {}

    def __len__(self) -> int:
        return len(self.rows)

    def typed(self, column: int, kind: str, period: str | None = None) -> list:
        """One value per row: the typed value, or None when missing or unreadable."""
        key = (column, kind, period)
        if key not in self._typed:
            position, out = self.at[column], []
            # Reading a cell is a pure function of its text, so equal cells are read once.
            seen: dict = {}
            for row in self.rows:
                cell = row[position]
                if cell in seen:
                    out.append(seen[cell])
                    continue
                if is_missing(cell):
                    value = None
                elif kind == CATEGORY:
                    value = cell
                else:
                    value = parse(cell, kind, self.source.comma)
                    if value is not None and period:
                        value = period_key(value, period)
                if len(seen) < REMEMBERED:
                    seen[cell] = value
                out.append(value)
            self._typed[key] = out
        return self._typed[key]

    def counts(self, column: int, kind: str) -> tuple[int, int, int]:
        """(valid, missing, unreadable) cells of a column read as `kind`."""
        values, position = self.typed(column, kind), self.at[column]
        missing = sum(is_missing(row[position]) for row in self.rows)
        valid = sum(v is not None for v in values)
        return valid, missing, len(values) - missing - valid


def percent(part, whole) -> float | None:
    if part is None or not whole:
        return None
    return round(100 * float(part) / float(whole), 4)


def measure(fn: str, values: list | None, rows: int):
    """`values` holds None for missing or unreadable cells; None means no column (count rows)."""
    if values is None:
        return rows
    present = [v for v in values if v is not None]
    if fn == "count":
        return len(present)
    if fn == "unique":
        return len(set(present))
    if not present:
        return None
    return {
        "sum": stats.total,
        "mean": stats.mean,
        "median": lambda v: stats.quantile(v, 0.5),
        "min": min,
        "max": max,
        "variance": stats.variance,
        "std_dev": stats.std_dev,
    }[fn](present)


def _column_values(table: Table, spec: dict):
    """The values a measure reads: numbers for numeric functions, else the cell text."""
    if spec.get("column") is None:
        return None
    kind = NUMBER if spec["fn"] not in ("count", "unique") else CATEGORY
    return table.typed(spec["column"], kind)


def _key_values(table: Table, spec) -> list:
    if isinstance(spec, dict):
        if spec.get("period") is not None:
            return table.typed(spec["column"], TIME, spec["period"])
        spec = spec["column"]
    return table.typed(spec, CATEGORY)


def _groups(keys: list[list], count: int) -> dict[tuple, list[int]]:
    found: dict[tuple, list[int]] = {}
    for i in range(count):
        found.setdefault(tuple(k[i] for k in keys), []).append(i)
    return found


def _pick(values, rows):
    return None if values is None else [values[i] for i in rows]


def _label(stored: str, expected: str) -> bool:
    """Stored labels are cut at 200 characters, with an ellipsis."""
    return stored == expected or (stored.endswith("…") and expected.startswith(stored[:-1]))


def _stored(label: str | None) -> str | None:
    """A label as a result keeps it."""
    return f"{label[:200]}…" if label is not None and len(label) > 200 else label


# --- operations ---------------------------------------------------------------------------


def _one(value) -> list[int]:
    return [value] if isinstance(value, int) and not isinstance(value, bool) else []


def _keys(params: dict) -> list:
    """The keys of a ratio: none, one, or a list of them."""
    asked = params.get("group_by")
    return asked if isinstance(asked, list) else [] if asked is None else [asked]


def needs(operation: str, params: dict) -> list[int]:
    """The columns an operation reads, or Unsupported."""
    if operation == "rows":
        return list(params["columns"])
    if operation in ("summary", "correlation"):
        return list(params["columns"])
    if operation in ("frequency", "distribution"):
        return _one(params["column"])
    if operation == "aggregate":
        keys = [k["column"] if isinstance(k, dict) else k for k in params.get("group_by", [])]
        return keys + [m["column"] for m in params["measures"] if m.get("column") is not None]
    if operation == "ratio":
        keys = [k["column"] if isinstance(k, dict) else k for k in _keys(params)]
        sides = (params["numerator"], params["denominator"])
        return keys + [m["column"] for m in sides if m.get("column") is not None]
    if operation == "ranking":
        return _one(params["category"]) + _one(params["measure"].get("column"))
    if operation in ("compare", "trend"):
        chosen = params.get("measure") or {}
        return _one(params["column"]) + _one(chosen.get("column"))
    raise Unsupported


def summary(table: Table, params: dict, data: dict, parts: dict) -> None:
    part = parts.setdefault("summary", Part("summary"))
    part.same("columns", [c["column"] for c in data["columns"]], list(params["columns"]))
    for item in data["columns"]:
        index = item["column"]
        if index not in table.at:
            continue
        kind = _KINDS[table.source.columns[index].type]
        if table.source.columns[index].type == "text":
            for guess in (NUMBER, TIME):
                valid, _, bad = table.counts(index, guess)
                if valid and valid >= DOMINANT_SHARE * (valid + bad):
                    kind = guess
                    break
        valid, missing, bad = table.counts(index, kind)
        where = f"columns[{index}]"
        part.same(f"{where}.kind", item["kind"], kind)
        part.same(f"{where}.count", item["count"], valid)
        part.same(f"{where}.missing", item["missing"], missing)
        part.same(f"{where}.invalid", item["invalid"], bad)
        present = [v for v in table.typed(index, kind) if v is not None]
        part.same(f"{where}.unique", item["unique"], len(set(present)))
        if kind == NUMBER:
            wanted = {
                "sum": stats.total(present),
                "mean": stats.mean(present),
                "median": stats.quantile(present, 0.5),
                "min": min(present, default=None),
                "max": max(present, default=None),
                "variance": stats.variance(present),
                "std_dev": stats.std_dev(present),
                "q1": stats.quantile(present, 0.25),
                "q3": stats.quantile(present, 0.75),
            }
            for name, value in wanted.items():
                part.check(f"{where}.{name}", item.get(name), value)
        elif kind == TIME:
            part.same(f"{where}.min", item.get("min"), min(present, default=None))
            part.same(f"{where}.max", item.get("max"), max(present, default=None))
        else:
            counter = Counter(present)
            best = max(counter.values(), default=0)
            part.same(f"{where}.top_count", item.get("top_count"), best)
            if best and counter.get(item.get("top")) != best:
                part.same(f"{where}.top", item.get("top"), "a most frequent value")


def frequency(table: Table, params: dict, data: dict, parts: dict) -> None:
    part = parts.setdefault("frequency", Part("frequency"))
    cells = [v for v in table.typed(params["column"], CATEGORY) if v is not None]
    counter = Counter(cells)
    part.same("distinct", data["distinct"], len(counter))
    part.same("counted", data["counted"], len(cells))
    listed = data["values"]
    best = sorted(counter.values(), reverse=True)[: params.get("limit", 20)]
    part.same("values.counts", sorted((v["count"] for v in listed), reverse=True), best)
    for at, item in enumerate(listed):
        known = next((n for v, n in counter.items() if _label(item["value"], v)), None)
        part.same(f"values[{at}].count", item["count"], known)
        part.check(f"values[{at}].percent", item["percent"], percent(item["count"], len(cells)))
    part.same("other_count", data["other_count"], len(cells) - sum(v["count"] for v in listed))


def _averages(
    table: Table, part: Part, data: dict, asked: list, specs: list, most: int,
    sort: tuple[int, str] | None = None,
) -> None:  # fmt: skip
    """What an average period comes to, for each of the other keys: a result of an older engine does
    not have it. `asked` are the keys, `specs` the measures, `most` how many categories are told,
    `sort` the measure and the order that were asked for."""
    if "averages" not in data:
        return
    listed = data["averages"]
    dated = [i for i, key in enumerate(asked) if isinstance(key, dict) and key.get("period")]
    if len(dated) != 1:
        part.same("averages", "given", "nothing to average")
        return
    keys = [_key_values(table, key) for key in asked]
    dates = keys.pop(dated[0])
    inside: dict[tuple, dict[str, list[int]]] = {}
    for i, date in enumerate(dates):
        if date is not None:
            others = tuple(_stored(key[i]) for key in keys)
            inside.setdefault(others, {}).setdefault(date, []).append(i)
    expected = {}
    for spec in specs:
        fn = "sum" if spec["fn"] == "mean" else spec["fn"]  # the mean is that of a row
        if fn not in ("sum", "count", "unique"):
            continue
        values = _column_values(table, spec | {"fn": fn})
        for others, periods in inside.items():
            of_each = [measure(fn, _pick(values, rows), len(rows)) for rows in periods.values()]
            if known := [value for value in of_each if value is not None]:
                expected[others, fn, spec.get("column")] = len(known), stats.mean(known)
    shown = {tuple(item.get("key", ())) for item in listed}
    every = len({others for others, *_ in expected})
    part.same("averages.keys", len(shown), min(most, every))
    part.same("averages.count", data.get("averages_count", every), every)
    due = sum(others in shown for others, *_ in expected)
    part.same("averages.length", len(listed), due)
    for i, item in enumerate(listed):
        found = expected.get((tuple(item.get("key", ())), item["fn"], item["column"]))
        if found is None:
            part.same(f"averages[{i}]", "an average of the file", "not in the file")
            continue
        part.same(f"averages[{i}].per", item["per"], asked[dated[0]]["period"])
        part.same(f"averages[{i}].periods", item["periods"], found[0])
        part.check(f"averages[{i}].average", item["average"], found[1])
    if "averages_order" in data:  # older ones came by name, and did not say so
        part.same("averages.order", data["averages_order"], sort and sort[1])
        by = specs[sort[0] if sort else 0]
        of = "sum" if by["fn"] == "mean" else by["fn"], by.get("column")
        best = sorted(
            (mean for (_, *what), (_, mean) in expected.items() if tuple(what) == of),
            reverse=data["averages_order"] == "desc",
        )[:most]
        told = [item["average"] for item in listed if (item["fn"], item["column"]) == of]
        part.same("averages.best", len(told), len(best))
        for i, (one, rank) in enumerate(zip(told, best, strict=False)):
            part.check(f"averages.rank[{i}]", one, rank)


def aggregate(table: Table, params: dict, data: dict, parts: dict) -> None:
    keys = [_key_values(table, k) for k in params.get("group_by", [])]
    specs = params["measures"]
    values = [_column_values(table, m) for m in specs]
    n = len(table)
    totals = [measure(m["fn"], v, n) for m, v in zip(specs, values, strict=True)]
    part = parts.setdefault("aggregate", Part("aggregate"))
    for at, value in enumerate(totals):
        part.check(f"totals[{at}]", data["totals"][at], value)
    if not keys:
        return
    grouped = _groups(keys, n)
    expected = {
        tuple(map(_stored, key)): [
            measure(m["fn"], _pick(v, rows), len(rows)) for m, v in zip(specs, values, strict=True)
        ]
        for key, rows in grouped.items()
    }
    part.same("group_count", data["group_count"], len(grouped))
    listed = data["groups"]
    part.same("groups.length", len(listed), min(params.get("limit", 100), len(grouped)))
    for at, group in enumerate(listed):
        found = expected.get(tuple(group["key"]))
        if found is None:
            part.same(f"groups[{at}].key", "a group of the file", "not in the file")
            continue
        for m, (value, want) in enumerate(zip(group["values"], found, strict=True)):
            part.check(f"groups[{at}].values[{m}]", value, want)
            additive = specs[m]["fn"] in ("count", "sum") and want is not None
            shown = percent(want, totals[m]) if additive else None
            part.check(f"groups[{at}].shares[{m}]", group["shares"][m], shown)
    sort_by = params.get("sort_by")
    if sort_by is not None and listed:
        descending = params.get("order", "desc") == "desc"
        every = sorted(
            (v[sort_by] for v in expected.values() if v[sort_by] is not None), reverse=descending
        )
        shown = [g["values"][sort_by] for g in listed if g["values"][sort_by] is not None]
        part.same("groups.order", shown == sorted(shown, reverse=descending), True)
        for at, (a, b) in enumerate(zip(shown, every, strict=False)):
            part.check(f"groups.rank[{at}]", a, b)
    sort = None if sort_by is None else (sort_by, params.get("order", "desc"))
    _averages(table, part, data, params["group_by"], specs, params.get("limit", 100), sort)


def ratio(table: Table, params: dict, data: dict, parts: dict) -> None:
    part = parts.setdefault("ratio", Part("ratio"))
    specs = [params["numerator"], params["denominator"]]
    values = [_column_values(table, spec) for spec in specs]

    def divided(rows) -> dict:
        over, under = (
            measure(spec["fn"], _pick(v, rows), len(rows))
            for spec, v in zip(specs, values, strict=True)
        )
        known = over is not None and under
        found = float(over) / float(under) if known else None
        return {"numerator": over, "denominator": under, "ratio": found}

    def same(where: str, told: dict, want: dict) -> None:
        for name, value in want.items():
            part.check(f"{where}.{name}", told[name], value)

    same("overall", data["overall"], divided(range(len(table))))
    asked, listed = _keys(params), data["groups"]
    if not asked:
        part.same("groups.length", len(listed), 0)
        return
    keys = [_key_values(table, key) for key in asked]
    expected = {
        tuple(map(_stored, key)): divided(rows) for key, rows in _groups(keys, len(table)).items()
    }
    part.same("group_count", data.get("group_count", len(expected)), len(expected))
    part.same("groups.length", len(listed), min(params.get("limit", 100), len(expected)))
    for at, group in enumerate(listed):
        key = group["key"] if isinstance(group["key"], list) else [group["key"]]
        if want := expected.get(tuple(key)):
            same(f"groups[{at}]", group, want)
        else:
            part.same(f"groups[{at}].key", "a group of the file", "not in the file")
    if params.get("order"):
        best = sorted(
            (v["ratio"] for v in expected.values() if v["ratio"] is not None),
            reverse=params["order"] == "desc",
        )
        told = [group["ratio"] for group in listed if group["ratio"] is not None]
        part.same("groups.best", len(told), min(len(listed), len(best)))
        for at, (a, b) in enumerate(zip(told, best, strict=False)):
            part.check(f"groups.rank[{at}]", a, b)


def ranking(table: Table, params: dict, data: dict, parts: dict) -> None:
    spec = params["measure"]
    keys = table.typed(params["category"], CATEGORY)
    values = _column_values(table, spec)
    part = parts.setdefault("ranking", Part("ranking"))
    total = measure(spec["fn"], values, len(table))
    part.check("total", data["total"], total)
    found = {
        k[0]: measure(spec["fn"], _pick(values, rows), len(rows))
        for k, rows in _groups([keys], len(table)).items()
        if k[0] is not None
    }
    part.same("categories", data["categories"], len(found))
    known = {k: v for k, v in found.items() if v is not None}
    n = params.get("n", 5)
    additive = spec["fn"] in ("count", "sum")
    for side, descending in (("top", True), ("bottom", False)):
        want = sorted(known.values(), reverse=descending)[:n]
        listed = data[side]
        part.same(f"{side}.length", len(listed), len(want))
        results = [r["result"] for r in listed]
        part.same(f"{side}.order", results == sorted(results, reverse=descending), True)
        for at, (item, rank) in enumerate(zip(listed, want, strict=False)):
            part.check(f"{side}[{at}].result", item["result"], rank)
            own = next((v for k, v in known.items() if _label(item["value"], k)), None)
            part.check(f"{side}[{at}].value", item["result"], own)
            shown = percent(rank, total) if additive else None
            part.check(f"{side}[{at}].share", item["share"], shown)


def compare(table: Table, params: dict, data: dict, parts: dict) -> None:
    spec = params["measure"]
    period = params.get("period")
    values = _column_values(table, spec)
    part = parts.setdefault("compare", Part("compare"))
    if period is None:
        keys, wanted = table.typed(params["column"], CATEGORY), [params["first"], params["second"]]
    else:
        keys, wanted = table.typed(params["column"], TIME, period), []
        for w in (params["first"], params["second"]):
            moment = parse(w.strip(), TIME, False)
            wanted.append(period_key(moment, period) if moment else w.strip())
    grouped = _groups([keys], len(table))
    results = []
    for name, value in zip(("first", "second"), wanted, strict=True):
        rows = grouped.get((value,), [])
        result = measure(spec["fn"], _pick(values, rows), len(rows)) if rows else None
        results.append(result)
        part.same(f"{name}.value", data[name]["value"], _stored(value))
        part.check(f"{name}.result", data[name]["result"], result)
        part.same(f"{name}.rows", data[name]["rows"], len(rows))
    a, b = results
    both = a is not None and b is not None
    change = float(b) - float(a) if both else None
    part.check("difference", data["difference"], change)
    shown = percent(change, abs(float(a))) if both else None
    part.check("percent_change", data["percent_change"], shown)
    part.check("ratio", data["ratio"], float(b) / float(a) if both and a != 0 else None)


def _step(key: str, period: str) -> str:
    if period == "year":
        return f"{int(key) + 1:04d}"
    if period == "quarter":
        year, quarter = int(key[:4]), int(key[-1])
        return f"{year + quarter // 4:04d}-Q{quarter % 4 + 1}"
    if period == "month":
        year, month = int(key[:4]), int(key[5:7])
        return f"{year + month // 12:04d}-{month % 12 + 1:02d}"
    if period == "day":
        return (dt.date.fromisoformat(key) + dt.timedelta(days=1)).isoformat()
    monday = dt.date.fromisocalendar(int(key[:4]), int(key[-2:]), 1) + dt.timedelta(weeks=1)
    iso = monday.isocalendar()
    return f"{iso[0]:04d}-W{iso[1]:02d}"


def trend(table: Table, params: dict, data: dict, parts: dict) -> None:
    period = params.get("period", "month")
    spec = params.get("measure") or {"fn": "count"}
    values = _column_values(table, spec)
    part = parts.setdefault("trend", Part("trend"))
    moments = table.typed(params["column"], TIME)
    keys = table.typed(params["column"], TIME, period)
    found = {
        k[0]: (measure(spec["fn"], _pick(values, rows), len(rows)), len(rows))
        for k, rows in _groups([keys], len(table)).items()
        if k[0] is not None
    }
    dates = [m for m in moments if m is not None]
    part.same("first_date", data["first_date"], min(dates)[:10] if dates else None)
    part.same("last_date", data["last_date"], max(dates)[:10] if dates else None)
    empty = 0 if spec["fn"] in ("count", "sum", "unique") else None
    series: list[tuple] = []
    at, previous = min(found, default=None), None
    while at is not None and len(series) < 2000:
        value, count = found.get(at, (empty, 0))
        usable = value is not None and previous is not None
        change = float(value) - float(previous) if usable else None
        shown = percent(change, abs(float(previous))) if usable else None
        series.append((at, value, count, change, shown))
        previous = value
        if at == max(found):
            break
        at = _step(at, period)
    listed = data["series"]
    part.same("series.length", len(listed), len(series))
    for i, (item, want) in enumerate(zip(listed, series, strict=False)):
        part.same(f"series[{i}].period", item["period"], want[0])
        part.check(f"series[{i}].result", item["result"], want[1])
        part.same(f"series[{i}].rows", item["rows"], want[2])
        part.check(f"series[{i}].change", item["change"], want[3])
        part.check(f"series[{i}].percent_change", item["percent_change"], want[4])
    _averages(table, part, data, [{"column": params["column"], "period": period}], [spec], 1)


def correlation(table: Table, params: dict, data: dict, parts: dict) -> None:
    method = params.get("method", "pearson")
    part = parts.setdefault("correlation", Part("correlation"))
    part.same("method", data["method"], method)
    columns = {c: table.typed(c, NUMBER) for c in params["columns"]}
    for at, pair in enumerate(data["pairs"]):
        first, second = columns.get(pair["a"]), columns.get(pair["b"])
        if first is None or second is None:
            part.same(f"pairs[{at}].columns", [pair["a"], pair["b"]], "chosen columns")
            continue
        both = [(x, y) for x, y in zip(first, second, strict=True) if None not in (x, y)]
        a, b = [p[0] for p in both], [p[1] for p in both]
        part.same(f"pairs[{at}].n", pair["n"], len(both))
        part.check(f"pairs[{at}].r", pair["r"], stats.correlation(a, b, method))


def distribution(table: Table, params: dict, data: dict, parts: dict) -> None:
    present = [v for v in table.typed(params["column"], NUMBER) if v is not None]
    part = parts.setdefault("distribution", Part("distribution"))
    n = len(present)
    low, high = (min(present), max(present)) if present else (None, None)
    part.same("count", data["count"], n)
    part.check("min", data["min"], low)
    part.check("max", data["max"], high)
    part.check("mean", data["mean"], stats.mean(present))
    part.check("std_dev", data["std_dev"], stats.std_dev(present))
    part.check("skewness", data["skewness"], stats.skewness(present) if low != high else None)
    for item in data["quantiles"]:
        part.check(f"quantile[{item['q']}]", item["value"], stats.quantile(present, item["q"]))
    if not n:
        part.same("histogram", data["histogram"], [])
        return
    bins = params.get("bins") or min(50, math.ceil(math.log2(n)) + 1)
    listed = data["histogram"]
    if low == high:
        part.same("histogram.counts", [b["count"] for b in listed], [n])
        return
    width = (float(high) - float(low)) / bins
    counts = [0] * bins
    for x in present:
        counts[min(int((x - low) / width), bins - 1)] += 1
    part.same("histogram.bins", len(listed), bins)
    part.same("histogram.counts", [b["count"] for b in listed], counts)
    for i, b in enumerate(listed[:bins]):
        part.check(f"histogram[{i}].from", b["from"], float(low) + i * width)


def rows(table: Table, params: dict, data: dict, parts: dict) -> None:
    """How many rows were found. The log keeps no copy of them, so there is nothing else in it."""
    parts.setdefault("rows", Part("rows")).same("matched", data["matched"], len(table))


OPERATIONS = {
    "rows": rows,
    "summary": summary,
    "frequency": frequency,
    "aggregate": aggregate,
    "ratio": ratio,
    "ranking": ranking,
    "compare": compare,
    "trend": trend,
    "correlation": correlation,
    "distribution": distribution,
}


def duplicates(source, *, max_cells: int, seconds: float) -> tuple[int, int]:
    """(rows, rows that repeat an earlier one) over every column; empty and missing are alike."""
    if source.rows * max(len(source.columns), 1) > max_cells:
        raise TooLarge
    deadline = time.monotonic() + seconds
    seen: Counter = Counter()
    for batch in source.batches(list(range(len(source.columns))), BATCH):
        if time.monotonic() > deadline:
            raise TimedOut
        seen.update(tuple("" if c is None else c for c in row[1:]) for row in batch)
    return source.rows, sum(n - 1 for n in seen.values())
