"""Lets the analytics engine read one sheet of a preview index, only the columns it asks for."""

from collections.abc import Iterator, Sequence
from contextlib import closing
from pathlib import Path

from dataanalix_engine.analytics import Column

from app.preview import index


class IndexSource:
    def __init__(self, path: Path, sheet: int, info: dict):
        self.path = path
        self.table = f"sheet{sheet:d}"  # positions only: nothing from the file reaches SQL text
        self.columns = [Column(column["name"], column["type"]) for column in info["columns"]]
        self.rows = info["rows"]
        self.comma = info["comma"]

    def batches(self, columns: Sequence[int], size: int) -> Iterator[list[tuple]]:
        wanted = "".join(f", c{column:d}" for column in columns)
        with closing(index.open_readonly(self.path)) as db:
            found = db.execute(f"select n{wanted} from {self.table} order by n")
            while batch := found.fetchmany(size):
                yield batch
