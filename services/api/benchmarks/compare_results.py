"""Writes everything the file pipeline concludes about one messy synthetic file, to compare runs.

    python benchmarks/compare_results.py after.json
    # in a copy of an earlier version (PYTHONPATH=<copy>/analysis-engine/src), then:
    python benchmarks/compare_results.py before.json     # the two files must be identical

Covers the index and its types, the profile, ten analyses with their independent verification, and
two cleaning runs with the checksum of the cleaned file. Timings are left out.
"""

import hashlib
import json
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dataanalix_engine import analytics, verification

from app.analysis.source import IndexSource
from app.cleaning import engine
from app.preview import index
from app.profiling import service as prof

rng = random.Random(5)
NASTY = [
    "",
    " ",
    "\u00a0",
    "0",
    "007",
    "-1",
    "1,5",
    "1.5",
    "1e5",
    "true",
    "FALSE",
    " 12 ",
    "2026-01-05",
    "2026-13-40",
    "05.01.2026",
    "2026-01-05 10:30",
    "text",
    "Text",
    "N/A",
    "é",
    "99999",
    "3.14159",
]
folder = Path(tempfile.mkdtemp())
src = folder / "d.csv"
with src.open("w", newline="", encoding="utf-8") as f:
    f.write("when,product,city,qty,price,note,mixed\n")
    for i in range(40000):
        city = ["A", "B", "C"][i % 3] if i % 50 else ""
        price = (i * 7) % 1000 / 10 if i % 31 else ""
        product = ["Apple", "banana", "Cherry ", "apple"][i % 4]
        day = f"2026-{1 + i % 12:02d}-{1 + i % 28:02d}"
        f.write(f"{day},{product},{city},{i % 9},{price},n{i % 3000},{rng.choice(NASTY)}\n")
idx = folder / "i.sqlite"
meta = index.build(src, "csv", idx)
out = {"meta": meta, "profile": prof.compute(idx)}
data = IndexSource(idx, 0, index.read_meta(idx)[0])
total = {"fn": "sum", "column": 4}
ops = [
    ("summary", {"columns": [3, 4, 6]}),
    ("summary", {"columns": [0]}),
    ("trend", {"column": 0, "period": "month", "measure": total}),
    ("ranking", {"category": 1, "measure": total, "n": 5}),
    ("frequency", {"column": 2}),
    (
        "aggregate",
        {"group_by": [2, 1], "measures": [total, {"fn": "count"}, {"fn": "median", "column": 3}]},
    ),
    ("distribution", {"column": 3}),
    ("correlation", {"columns": [3, 4]}),
    ("outliers", {"column": 4}),
    ("aggregate", {"group_by": [6], "measures": [{"fn": "count"}]}),
]
runs = []
for op, p in ops:
    try:
        r = analytics.run(data, op, p)
        r.pop("duration_ms", None)
        v = verification.verify(
            data,
            op,
            p,
            [],
            json.loads(
                json.dumps({k: r[k] for k in ("rows_total", "rows_used", "data")}, default=str)
            ),
        )
        runs.append({"op": op, "result": r, "verify": {k: v[k] for k in ("status", "reason")}})
    except analytics.AnalyticsError as e:
        runs.append({"op": op, "error": e.code})
out["runs"] = runs
steps = [
    {"op": "trim", "columns": [], "collapse_spaces": True},
    {"op": "case", "columns": [1], "mode": "lower"},
    {"op": "blank_placeholders", "columns": []},
    {"op": "fill", "column": 4, "method": "mean", "value": None},
    {"op": "drop_duplicates", "columns": [], "keep": "first"},
]
for name, st in (
    ("all", steps),
    (
        "convert",
        [
            {"op": "convert", "column": 6, "to": "integer", "invalid": "empty"},
            {"op": "drop_missing", "columns": [2]},
        ],
    ),
):
    try:
        out["clean_" + name] = engine.clean(
            idx, 0, st, Path(tempfile.mkdtemp()), folder / f"{name}.csv"
        )
        out["csv_" + name] = hashlib.sha256((folder / f"{name}.csv").read_bytes()).hexdigest()
    except Exception as e:
        out["clean_" + name] = repr(type(e)) + str(getattr(e, "code", ""))
text = json.dumps(out, sort_keys=True, default=str)
print(len(text), hashlib.sha256(text.encode()).hexdigest())
Path(sys.argv[1]).write_text(text)
