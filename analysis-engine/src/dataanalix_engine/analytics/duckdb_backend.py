"""Out-of-memory execution with DuckDB, for large tables.

Rows are copied batch by batch into a throwaway database file, so memory does not follow the
file. DuckDB may not read other files, load extensions or go over its memory limit. Every
identifier is one the engine made itself; values are passed as parameters.
"""

import tempfile
import threading
import time
from pathlib import Path

import duckdb
import pandas as pd

from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.analytics.loading import ROW

_AGGREGATES = {
    "count": "count({0})",
    "unique": "count(distinct {0})",
    "min": "min({0})",
    "max": "max({0})",
    "sum": "fsum({0})",
    "mean": "fsum({0}) / nullif(count({0}), 0)",
    "median": "median({0})",
    "variance": "var_samp({0})",
    "std_dev": "stddev_samp({0})",
    "skewness": "skewness({0})",
}


class DuckBackend:
    name = "duckdb"

    def __init__(self, fields, numeric, *, memory_mb: int, threads: int, deadline: float):
        self._folder = tempfile.TemporaryDirectory(prefix="dataanalix-duck-")
        folder = Path(self._folder.name)
        self._db = duckdb.connect(
            str(folder / "work.duckdb"),
            config={
                "memory_limit": f"{memory_mb:d}MB",
                "threads": threads,
                "preserve_insertion_order": False,
                "temp_directory": str(folder / "spill"),
                "autoinstall_known_extensions": False,
                "autoload_known_extensions": False,
            },
        )
        self._db.execute("set enable_external_access = false")
        self._db.execute("set lock_configuration = true")
        self._fields = [ROW, *fields]
        self._deadline = deadline
        types = ", ".join(
            f"{name} {'bigint' if name == ROW else 'double' if name in numeric else 'varchar'}"
            for name in self._fields
        )
        self._db.execute(f"create table t ({types})")
        self._timer = threading.Timer(max(deadline - time.monotonic(), 0.01), self._db.interrupt)
        self._timer.daemon = True
        self._timer.start()

    def close(self) -> None:
        self._timer.cancel()
        self._db.close()
        self._folder.cleanup()

    def _run(self, query: str, parameters=()) -> list[tuple]:
        if time.monotonic() > self._deadline:
            raise AnalyticsError("analysis_timeout")
        try:
            return self._db.execute(query, list(parameters)).fetchall()
        except duckdb.InterruptException as exc:
            raise AnalyticsError("analysis_timeout") from exc
        except duckdb.OutOfMemoryException as exc:
            raise AnalyticsError("analysis_too_large") from exc

    def append(self, batch: dict) -> None:
        frame = pd.DataFrame(
            {name: pd.Series(batch[name], dtype=batch[name].dtype) for name in self._fields}
        )
        self._db.register("batch", frame)
        try:
            self._run(f"insert into t select {', '.join(self._fields)} from batch")
        finally:
            self._db.unregister("batch")

    def group(self, keys, measures, order=None, limit=None):
        parameters, selected = [], list(keys)
        for function, *rest in measures:
            name = rest[0] if rest else None
            if name is None:
                selected.append("count(*)")
            elif function == "quantile":
                selected.append(f"quantile_cont({name}, ?)")
                parameters.append(rest[1])
            else:
                selected.append(_AGGREGATES[function].format(name))
        if not keys:
            return self._run(f"select {', '.join(selected)} from t", parameters), 1
        grouped = f"from t group by {', '.join(keys)}"
        total = self._run(f"select count(*) from (select 1 {grouped})")[0][0]
        by = [f"{key} asc nulls last" for key in keys]
        if order is not None:
            at, descending = order
            by.insert(0, f"{at + 1:d} {'desc' if descending else 'asc'} nulls last")
        query = f"select {', '.join(selected)} {grouped} order by {', '.join(by)}"
        if limit is not None:
            query += f" limit {limit:d}"
        return self._run(query, parameters), total

    def select(self, fields, sort, limit):
        by = [f"{name} {'desc' if down else 'asc'} nulls last" for name, down in sort]
        return self._run(
            f"select {', '.join(fields)} from t order by {', '.join([*by, ROW])} limit {limit:d}"
        )

    def histogram(self, field, low, width, bins):
        counts = [0] * bins
        # floor() first: a plain cast would round to the nearest bin.
        for at, count in self._run(
            f"select least(cast(floor(({field} - ?) / ?) as bigint), ?), count(*) from t"
            f" where {field} is not null group by 1",
            [low, width, bins - 1],
        ):
            counts[at] = count
        return counts

    def mad(self, field, median):
        return self._run(f"select median(abs({field} - ?)) from t", [median])[0][0]

    def outside(self, field, low, high, examples):
        where = f"from t where {field} < ? or {field} > ?"
        count = self._run(f"select count(*) {where}", [low, high])[0][0]
        first = self._run(
            f"select {ROW}, {field} {where} order by {ROW} limit {examples:d}", [low, high]
        )
        return count, first

    def sample(self, fields, filled, limit):
        where = " and ".join(f"{name} is not null" for name in filled)
        total = self._run(f"select count(*) from t where {where}")[0][0]
        step = -(-total // limit) if total else 1
        chosen = f"(nth - 1) % {step:d} = 0"
        extremes = ""
        if step > 1:
            extremes = "".join(
                f" or {ROW} = (select {ROW} from t where {where}"
                f" order by {name} {direction}, {ROW} limit 1)"
                for name in filled
                for direction in ("asc", "desc")
            )
        numbered = f"select *, row_number() over (order by {ROW}) nth from t where {where}"
        return total, self._run(
            f"select {', '.join(fields)} from ({numbered}) where {chosen}{extremes} order by {ROW}"
        )

    def whiskers(self, field, by, key, low, high, examples):
        where, parameters = f"{field} is not null", []
        if by is not None:
            where += f" and {by} is not distinct from ?"
            parameters.append(key)
        inside = f"{field} between ? and ?"
        start, end = self._run(
            f"select min({field}), max({field}) from t where {where} and {inside}",
            [*parameters, low, high],
        )[0]
        beyond = f"from t where {where} and not ({inside})"
        count = self._run(f"select count(*) {beyond}", [*parameters, low, high])[0][0]
        first = self._run(
            f"select {ROW}, {field} {beyond} order by {ROW} limit {examples:d}",
            [*parameters, low, high],
        )
        return start, end, count, first

    def correlation(self, first, second, method):
        pairs = (
            f"select {first} a, {second} b from t"
            f" where {first} is not null and {second} is not null"
        )
        if method == "spearman":  # ties get the average of their ranks
            pairs = (
                "select rank() over (order by a) + (count(*) over (partition by a) - 1) / 2.0 a,"
                " rank() over (order by b) + (count(*) over (partition by b) - 1) / 2.0 b"
                f" from ({pairs})"
            )
        count, low_a, high_a, low_b, high_b = self._run(
            f"select count(*), min(a), max(a), min(b), max(b) from ({pairs})"
        )[0]
        if count < 3 or low_a == high_a or low_b == high_b:
            return None, count
        return self._run(f"select corr(a, b) from ({pairs})")[0][0], count
