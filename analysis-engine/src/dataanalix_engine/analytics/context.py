"""What one run shares: the source, its limits, the loaded values and the warnings."""

import time
from dataclasses import dataclass

from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.analytics.loading import DOMINANT_SHARE, Field, Filter, Loaded, load
from dataanalix_engine.analytics.results import EXACT
from dataanalix_engine.analytics.source import Source
from dataanalix_engine.analytics.validation import CATEGORY, NUMBER, TIME, kind


@dataclass(frozen=True)
class Limits:
    # From this many cells (rows x columns read) DuckDB is used instead of pandas.
    duckdb_cells: int = 1_000_000
    memory_mb: int = 384
    threads: int = 2
    seconds: float = 60
    groups: int = 1000  # rows of a grouped result


class Context:
    def __init__(self, source: Source, filters: list[Filter], limits: Limits):
        self.source, self.filters, self.limits = source, filters, limits
        self.deadline = time.monotonic() + limits.seconds
        self.loaded = Loaded()
        self.used: dict[int, None] = {index: None for index, _ in filters}  # an ordered set
        self._warnings: dict[tuple, int | None] = {}
        self.backend = None

    def warn(self, code: str, column: int | None = None, count: int | None = None) -> None:
        self._warnings[code, column] = count

    @property
    def warnings(self) -> list[dict]:
        return [{"code": c, "column": col, "count": n} for (c, col), n in self._warnings.items()]

    def load(self, fields: list[Field]):
        """Reads `fields` once and returns the backend that holds them."""
        fields = list(dict.fromkeys(fields))
        self.used.update(dict.fromkeys(f.column for f in fields))
        names = [f.name for f in fields]
        numeric = {f.name for f in fields if f.kind == NUMBER and not f.period}
        if self.source.rows * max(len(fields), 1) >= self.limits.duckdb_cells:
            from dataanalix_engine.analytics.duckdb_backend import DuckBackend

            self.backend = DuckBackend(
                names,
                numeric,
                memory_mb=self.limits.memory_mb,
                threads=self.limits.threads,
                deadline=self.deadline,
            )
        else:
            from dataanalix_engine.analytics.pandas_backend import PandasBackend

            self.backend = PandasBackend(names, numeric)
        for batch in load(self.source, fields, self.filters, self.deadline, self.loaded):
            self.backend.append(batch)
        return self.backend

    def close(self) -> None:
        if self.backend is not None:
            self.backend.close()

    def readable(self, field: Field) -> bool:
        """Whether the filled cells of a column are mostly of the field's kind."""
        count = self.loaded.counts[field.name]
        filled = count.filled + count.invalid
        return not filled or count.filled >= DOMINANT_SHARE * filled

    def require(self, field: Field) -> None:
        """Refuses a column used as numbers or dates that it does not hold, and says what was
        left out of one that does."""
        if field.kind != CATEGORY and not self.readable(field):
            raise AnalyticsError("analysis_wrong_type", field.column)
        count = self.loaded.counts[field.name]
        if count.missing:
            self.warn("missing_excluded", field.column, count.missing)
        if count.invalid:
            self.warn("invalid_excluded", field.column, count.invalid)

    def number(self, index: int) -> Field:
        if kind(self.source, index) == TIME or self.source.columns[index].type == "boolean":
            raise AnalyticsError("analysis_wrong_type", index)
        return Field(index, NUMBER)

    def date(self, index: int, period: str | None = None) -> Field:
        if kind(self.source, index) == NUMBER or self.source.columns[index].type == "boolean":
            raise AnalyticsError("analysis_wrong_type", index)
        return Field(index, TIME, period)

    def check_precision(self, *numbers) -> None:
        if any(n is not None and abs(n) >= EXACT for n in numbers):
            self.warn("precision_limited")

    def similar(self, column: int, labels) -> None:
        """Warns when categories differ only in capitals or spaces: they are counted apart."""
        labels = [v for v in labels if isinstance(v, str)]
        apart = len(set(labels))
        together = len({" ".join(v.split()).casefold() for v in labels})
        if together < apart:
            self.warn("similar_categories", column, apart - together)
