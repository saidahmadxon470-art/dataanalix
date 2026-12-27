"""Opens a sheet for a question about it: its own columns and, when the file tells what the goods
cost the shop, the profit of every row as one more, the last. It is the profit of the desk."""

from pathlib import Path

from app.analysis.source import IndexSource
from app.dashboard import columns
from app.dashboard.source import with_profit
from app.preview import index


def open_sheet(path: Path, sheet: int) -> IndexSource | None:
    """None for a sheet that is not there or has no columns."""
    sheets = index.read_meta(path)
    if sheet >= len(sheets) or not sheets[sheet]["columns"]:
        return None
    roles, _ = columns.find(sheets[sheet])
    source, profit = with_profit(path, sheet, sheets[sheet], roles)
    source.sales, source.profit = roles["amount"], profit
    return source
