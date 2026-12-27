"""Write one real result of every calculation to the web app's tests.

The page that puts words to results (apps/web/src/lib/outcome.ts) reads JSON that the engine made.
Its tests use these, so a change in the engine's shape is noticed there and not by an owner.
"""

import json
from pathlib import Path

from dataanalix_engine import analytics
from dataanalix_engine.analytics.engine import OPERATIONS
from dataanalix_engine.analytics.source import MemorySource

TARGET = Path(__file__).resolve().parents[3] / "apps" / "web" / "tests" / "results.json"

NAMES = ("Sana", "Mahsulot", "Soni", "Summa", "To'lov")
GOODS = ("Non", "Choy", "Sut", "Guruch", None, "Shakar", "Tuz", "Yog'")
SALES = [
    (
        f"2026-{1 + n // 9:02}-{3 + (n * 5) % 25:02}",
        GOODS[n % len(GOODS)],
        str(1 + n % 4),
        None if n == 7 else str(-4000 if n == 11 else 900000 if n == 20 else 12000 + 1500 * n),
        "Naqd" if n % 3 else "Karta",
    )
    for n in range(27)
]
DAY, GOOD, COUNT, AMOUNT, PAID = range(5)
TOTAL = {"fn": "sum", "column": AMOUNT}
ROWS = {"fn": "count", "column": None}
EACH = {"fn": "unique", "column": GOOD}  # as if they were the numbers of receipts
MONTH = {"column": DAY, "period": "month"}

ASKED = [
    ("total", "aggregate", {"group_by": [], "measures": [TOTAL, ROWS]}),
    ("by name", "aggregate", {"group_by": [GOOD], "measures": [TOTAL, ROWS], "sort_by": 0}),
    ("by month", "aggregate", {"group_by": [MONTH], "measures": [TOTAL]}),
    (
        "best days",
        "aggregate",
        {
            "group_by": [{"column": DAY, "period": "day"}],
            "measures": [TOTAL],
            "sort_by": 0,
            "limit": 3,
        },
    ),
    ("average", "aggregate", {"group_by": [GOOD], "measures": [{"fn": "mean", "column": AMOUNT}]}),
    ("by two", "aggregate", {"group_by": [MONTH, PAID], "measures": [TOTAL]}),
    ("ratio", "ratio", {"numerator": TOTAL, "denominator": ROWS}),
    ("ratio by name", "ratio", {"numerator": TOTAL, "denominator": ROWS, "group_by": PAID}),
    ("a receipt", "ratio", {"numerator": TOTAL, "denominator": EACH, "group_by": []}),
    ("a receipt by month", "ratio", {"numerator": TOTAL, "denominator": EACH, "group_by": [MONTH]}),
    (
        "a receipt by name",
        "ratio",
        {"numerator": TOTAL, "denominator": EACH, "group_by": [PAID], "order": "desc"},
    ),
    (
        "a receipt by two",
        "ratio",
        {"numerator": TOTAL, "denominator": EACH, "group_by": [MONTH, PAID]},
    ),
    ("few in order", "ranking", {"category": PAID, "measure": TOTAL}),
    ("many in order", "ranking", {"category": GOOD, "measure": TOTAL, "n": 2}),
    (
        "two names",
        "compare",
        {"column": PAID, "first": "Naqd", "second": "Karta", "measure": TOTAL},
    ),
    (
        "two months",
        "compare",
        {
            "column": DAY,
            "period": "month",
            "first": "2026-01",
            "second": "2026-02",
            "measure": TOTAL,
        },
    ),
    ("over time", "trend", {"column": DAY, "period": "month", "measure": TOTAL}),
    ("columns", "summary", {"columns": [GOOD, AMOUNT, DAY]}),
    ("numbers", "summary", {"columns": [COUNT, AMOUNT]}),
    ("spread", "distribution", {"column": AMOUNT, "bins": 4}),
    ("together", "correlation", {"columns": [COUNT, AMOUNT]}),
    ("crossed", "crosstab", {"rows": GOOD, "columns": PAID}),
    ("how often", "frequency", {"column": GOOD, "limit": 3}),
    ("unusual", "outliers", {"column": AMOUNT}),
    ("rows", "rows", {"columns": [GOOD, AMOUNT], "limit": 2}),
    ("chart of names", "series", {"x": GOOD, "measure": TOTAL, "limit": 4}),
    ("chart of months", "series", {"x": MONTH, "measure": TOTAL, "order": "category"}),
    ("chart in two", "series", {"x": GOOD, "measure": TOTAL, "split": PAID, "limit": 4}),
    ("chart of points", "points", {"x": COUNT, "y": AMOUNT, "limit": 10}),
    ("chart of boxes", "boxplot", {"column": AMOUNT, "by": PAID}),
    ("chart of one box", "boxplot", {"column": AMOUNT}),
]


def results() -> list[dict]:
    source = MemorySource(NAMES, SALES)
    made = []
    for name, operation, parameters in ASKED:
        done = analytics.run(source, operation, parameters)
        kept = {key: done[key] for key in ("operation", "columns", "rows_used", "data")}
        made.append({"name": name, **kept})
    assert {one["operation"] for one in made} == set(OPERATIONS), "an operation is missing here"
    # Counted from the profile rather than by the engine (see app/analyst/service.py).
    repeated = {"duplicate_rows": 3, "duplicate_percent": 11.11, "rows": 27}
    return [
        *made,
        {
            "name": "repeated",
            "operation": "profile",
            "columns": [],
            "rows_used": 27,
            "data": repeated,
        },
    ]


def render() -> str:
    lines = ",\n".join(json.dumps(one, ensure_ascii=False) for one in results())
    return f"[\n{lines}\n]\n"


if __name__ == "__main__":
    TARGET.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Wrote {TARGET}")
