"""Opens a sheet for a question about it: its own columns and, when the file tells what the goods
cost the shop, the profit of every row as one more, the last. It is the profit of the desk."""

from pathlib import Path

from app.analysis.source import IndexSource
from app.dashboard import choice, columns
from app.dashboard.source import with_profit
from app.db.database import Row
from app.preview import index


def open_sheet(path: Path, sheet: int, dataset: Row | None = None) -> IndexSource | None:
    """None for a sheet that is not there or has no columns. Of the `dataset` only what its owner
    chose on the desk is looked at."""
    sheets = index.read_meta(path)
    if sheet >= len(sheets) or not sheets[sheet]["columns"]:
        return None
    info = sheets[sheet]
    roles, _ = columns.find(info, choice.columns(dataset or {}, sheet, info))
    source, profit = with_profit(path, sheet, info, roles)
    source.sales, source.profit, source.quantity = roles["amount"], profit, roles["quantity"]
    source.receipt = roles["receipt"]
    return source
