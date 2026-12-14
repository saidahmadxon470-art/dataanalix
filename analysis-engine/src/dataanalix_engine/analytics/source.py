"""Where the engine reads from. It knows nothing about files, databases or the web app."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Protocol

from dataanalix_engine import values

Row = Sequence  # (row number, then one str | None per requested column)


@dataclass(frozen=True)
class Column:
    name: str
    type: str  # as detected by `values.Detector`


class Source(Protocol):
    columns: Sequence[Column]
    rows: int
    comma: bool  # whether "1,5" is a number in this data

    def batches(self, columns: Sequence[int], size: int) -> Iterator[list[Row]]:
        """Only the requested columns, in row order, a bounded number of rows at a time."""
        ...


class MemorySource:
    """A table already in memory, with types detected the same way as for files."""

    def __init__(self, names: Sequence[str], rows: Sequence[Sequence], *, comma: bool = False):
        detectors = [values.Detector(comma) for _ in names]
        for row in rows:
            for detector, value in zip(detectors, row, strict=True):
                detector.add(value)
        self.columns = [Column(n, d.result) for n, d in zip(names, detectors, strict=True)]
        self.comma = comma
        self.rows = len(rows)
        self._rows = rows

    def batches(self, columns: Sequence[int], size: int) -> Iterator[list[Row]]:
        for start in range(0, self.rows, size):
            yield [
                (start + at + 1, *(row[c] for c in columns))
                for at, row in enumerate(self._rows[start : start + size])
            ]
