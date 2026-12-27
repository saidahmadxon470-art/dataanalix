"""What the model is told about a dataset: structure and summaries, never rows.

Column names are the user's own text, so they are cleaned and kept short. Sample values,
the most frequent values and examples of problems are left out on purpose.
"""

import re
from typing import Any

from app.analyst import profit, receipts

MAX_COLUMNS = 100
MAX_NAME = 80
# Of a table whose days stood side by side in the file, now one under another.
ONE_ROW = (
    "What one item came to in one {each}, not one sale. How many sales there were cannot be told: "
    "a count of rows is not it."
)
_ABOUT = {"profit": profit.ABOUT, "receipt": receipts.ABOUT}
_CONTROL = re.compile(r"[\x00-\x1f\x7f  ]+")


def clean(text: Any, limit: int = MAX_NAME) -> str:
    """Text from a file made safe to place in a prompt as data: no line breaks, bounded."""
    return _CONTROL.sub(" ", str(text)).strip()[:limit]


def _number(value: Any) -> Any:
    return value if isinstance(value, int | float) else None


def columns(source) -> list[dict]:
    """The columns of a sheet as it is read for a question, with a profit that was worked out. The
    `role` of the sales, of the profit, of the pieces and of the receipts is for this server."""
    found = [{"name": column.name, "type": column.type} for column in source.columns]
    for role in ("receipt", "sales", "profit", "quantity"):
        if (at := getattr(source, role)) is not None:
            found[at]["role"] = role
    return found


def build(
    dataset: dict, sheets: list[dict], sheet: int, known: list[dict], profile: dict | None
) -> dict:
    """`known` are the columns that a plan may use."""
    info = sheets[sheet]
    stats: list[dict] = []
    duplicates = None
    if profile and profile.get("status") == "ready" and sheet < len(profile.get("sheets", [])):
        shown = profile["sheets"][sheet]
        stats = shown["columns"]
        duplicates = {"rows": shown["duplicate_rows"], "percent": shown["duplicate_percent"]}
    told = []
    for index, column in enumerate(known[:MAX_COLUMNS]):
        entry: dict[str, Any] = {
            "index": index,
            "name": clean(column["name"]),
            "type": column["type"],
        }
        if about := _ABOUT.get(column.get("role")):
            entry["about"] = about
        if index < len(stats):
            found = stats[index]
            entry |= {
                "missing": found["missing"],
                "missing_percent": found["missing_percent"],
                "unique": found["unique"],
            }
            if found.get("numeric"):
                numeric = found["numeric"]
                entry["numeric"] = {
                    key: _number(numeric.get(key)) for key in ("mean", "median", "stddev")
                } | {"min": numeric["min"], "max": numeric["max"]}
            if found.get("date"):
                entry["date"] = {"min": found["date"]["min"], "max": found["date"]["max"]}
        told.append(entry)
    return {
        "dataset": {
            "name": clean(dataset["name"], 120),
            "version": "cleaned" if dataset.get("parent_id") else "original",
            "sheet": clean(info.get("name", ""), 60),
            "rows": info.get("rows"),
        }
        | ({"one_row": ONE_ROW.format(each=info["each"])} if "each" in info else {}),
        "columns": told,
        "columns_omitted": max(0, len(known) - MAX_COLUMNS),
        "duplicates": duplicates,
        "profile_ready": bool(stats),
    }
