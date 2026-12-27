"""Lets the analytics engine read one sheet of a preview index, only the columns it asks for."""

from collections.abc import Iterator, Sequence
from contextlib import closing
from pathlib import Path

from dataanalix_engine.analytics import Column

from app.preview import index


class IndexSource:
    # Where the money of the sales, the profit, the pieces and the numbers of the receipts are, for
    # a sheet that was opened for a question.
    sales: int | None = None
    profit: int | None = None
    quantity: int | None = None
    receipt: int | None = None

    def __init__(self, path: Path, sheet: int, info: dict):
        self.path = path
        self.table = f"sheet{sheet:d}"  # positions only: nothing from the file reaches SQL text
        self.columns = [Column(column["name"], column["type"]) for column in info["columns"]]
        self.rows = info["rows"]
        self.comma = info["comma"]
        # The names that a column writes in several ways, each with the one way it is read.
        self._same = {int(at): read for at, read in info.get("same", {}).items()}

    def batches(self, columns: Sequence[int], size: int) -> Iterator[list[tuple]]:
        wanted = "".join(f", {'one' if c in self._same else 'c'}{c:d}" for c in columns)
        with closing(index.open_readonly(self.path)) as db:
            found = db.execute(f"select n{wanted} from {self.table} order by n")
            while batch := found.fetchmany(size):
                yield batch

    def named(self, column: int, text: str) -> str:
        """How a name that someone asks for is written in the batches."""
        return self._same.get(column, {}).get(text, text)
