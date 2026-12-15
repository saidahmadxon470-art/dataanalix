"""What the model is told about a dataset: structure and summaries, never rows.

Column names are the user's own text, so they are cleaned and kept short. Sample values,
the most frequent values and examples of problems are left out on purpose.
"""

import re
from typing import Any

MAX_COLUMNS = 100
MAX_NAME = 80
_CONTROL = re.compile(r"[\x00-\x1f\x7f  ]+")


def clean(text: Any, limit: int = MAX_NAME) -> str:
    """Text from a file made safe to place in a prompt as data: no line breaks, bounded."""
    return _CONTROL.sub(" ", str(text)).strip()[:limit]


def _number(value: Any) -> Any:
    return value if isinstance(value, int | float) else None


def build(dataset: dict, sheets: list[dict], sheet: int, profile: dict | None) -> dict:
    info = sheets[sheet]
    stats: list[dict] = []
    duplicates = None
    if profile and profile.get("status") == "ready" and sheet < len(profile.get("sheets", [])):
        shown = profile["sheets"][sheet]
        stats = shown["columns"]
        duplicates = {"rows": shown["duplicate_rows"], "percent": shown["duplicate_percent"]}
    columns = []
    for index, column in enumerate(info["columns"][:MAX_COLUMNS]):
        entry: dict[str, Any] = {
            "index": index,
            "name": clean(column["name"]),
            "type": column["type"],
        }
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
        columns.append(entry)
    return {
        "dataset": {
            "name": clean(dataset["name"], 120),
            "version": "cleaned" if dataset.get("parent_id") else "original",
            "sheet": clean(info.get("name", ""), 60),
            "rows": info.get("rows"),
        },
        "columns": columns,
        "columns_omitted": max(0, len(info["columns"]) - MAX_COLUMNS),
        "duplicates": duplicates,
        "profile_ready": bool(stats),
    }
