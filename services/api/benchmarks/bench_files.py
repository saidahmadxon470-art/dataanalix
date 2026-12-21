"""Time and peak memory of the file work, one stage per process, on synthetic data.

    python benchmarks/bench_files.py                      # small, medium, large
    python benchmarks/bench_files.py --sizes xl           # about 50 MB, the upload maximum
    python benchmarks/bench_files.py --sizes large --stages index,profile --json out.json

No database, no network, no AI. A stage runs in its own process so that its peak memory is its
own, and is stopped if it passes --max-mb, so a run cannot exhaust the machine.
"""

import argparse
import ctypes
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PRODUCTS = ("Apple", "Banana", "Cherry", "Date", "Elder")
CITIES = ("Tashkent", "Samarkand", "Bukhara", "Andijan")
HEADER = ["sold_on", "product", "city", "qty", "revenue", "note"]
# "xl" is just under the 50 MiB upload maximum.
SIZES = {"small": 1_000, "medium": 50_000, "large": 300_000, "xl": 985_000}
XLSX_SIZES = {"xlsx_small": 1_000, "xlsx_medium": 50_000}
STAGES = (
    "validate",
    "index",
    "page",
    "profile",
    "summary",
    "aggregate",
    "trend",
    "verify",
    "clean",
)


def values(i: int) -> list:
    return [
        f"2026-{1 + i % 12:02d}-{1 + i % 28:02d}", PRODUCTS[i % 5], CITIES[i % 4],
        1 + i % 9, 100 + i % 900, f"synthetic row {i}",
    ]  # fmt: skip


def generate(folder: Path, size: str) -> Path:
    if size in XLSX_SIZES:
        from openpyxl import Workbook

        path = folder / f"{size}.xlsx"
        book = Workbook(write_only=True)
        sheet = book.create_sheet("data")
        sheet.append(HEADER)
        for i in range(XLSX_SIZES[size]):
            sheet.append(values(i))
        book.save(path)
    else:
        path = folder / f"{size}.csv"
        with path.open("w", encoding="utf-8", newline="") as out:
            out.write(",".join(HEADER) + "\n")
            for i in range(SIZES[size]):
                out.write(",".join(map(str, values(i))) + "\n")
    return path


# --- one stage, in the child process --------------------------------------------------------------

REQUESTS = {
    "summary": ("summary", {"columns": [4]}),
    "aggregate": ("aggregate", {"group_by": [2], "measures": [{"fn": "sum", "column": 4}]}),
    "trend": (
        "trend",
        {"column": 0, "period": "month", "measure": {"fn": "sum", "column": 4}},
    ),
}


def stage(name: str, source: Path, index_path: Path) -> None:
    from dataanalix_engine import analytics, verification

    from app.analysis.source import IndexSource
    from app.preview import index
    from app.uploads import validation

    file_format = source.suffix.lstrip(".")
    extra = {}
    before = time.perf_counter(), time.process_time()
    if name == "validate":
        validation.check(source, file_format)
    elif name == "index":
        index.build(source, file_format, index_path)
        extra["index_mb"] = round(index_path.stat().st_size / 1024 / 1024, 1)
    elif name == "page":
        info = index.read_meta(index_path)[0]
        kw = {"limit": 50, "max_cell": 1000}
        for label, change in (
            ("first", {"offset": 0, "search": "", "sort": None}),
            ("deep", {"offset": info["rows"] - 50, "search": "", "sort": None}),
            ("search", {"offset": 0, "search": "cherry", "sort": None}),
            ("sort", {"offset": 0, "search": "", "sort": 4}),
        ):
            started = time.perf_counter()
            index.read_page(index_path, 0, info, descending=False, **change, **kw)
            extra[f"{label}_ms"] = round((time.perf_counter() - started) * 1000, 1)
    elif name == "profile":
        from app.profiling import service

        service.compute(index_path)
    elif name == "clean":
        from app.cleaning import engine

        steps = [
            {"op": "trim", "columns": [], "collapse_spaces": True},
            {"op": "drop_duplicates", "columns": [], "keep": "first"},
        ]
        with tempfile.TemporaryDirectory() as folder:
            engine.clean(index_path, 0, steps, Path(folder))
    else:
        data = IndexSource(index_path, 0, index.read_meta(index_path)[0])
        operation, parameters = REQUESTS["aggregate" if name == "verify" else name]
        result = analytics.run(data, operation, parameters)
        extra["engine"] = result["engine"]
        if name == "verify":
            before = time.perf_counter(), time.process_time()
            report = verification.verify(data, operation, parameters, [], result)
            extra["status"] = report["status"]
    print(
        json.dumps(
            {
                "seconds": round(time.perf_counter() - before[0], 3),
                "cpu_seconds": round(time.process_time() - before[1], 3),
                "peak_mb": peak_mb(),
            }
            | extra
        )
    )


# --- memory ------------------------------------------------------------------------------------


class _Counters(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
        (name, ctypes.c_size_t)
        for name in ("peak", "now", "pp", "p", "pnp", "np", "pagefile", "peak_pagefile")
    ]


def _memory(handle=None) -> _Counters | None:
    if sys.platform != "win32":
        return None
    kernel, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    found = _Counters()
    ok = psapi.GetProcessMemoryInfo(
        handle or kernel.GetCurrentProcess(), ctypes.byref(found), ctypes.sizeof(found)
    )
    return found if ok else None


def peak_mb() -> float | None:
    if found := _memory():
        return round(found.peak / 1024 / 1024, 1)
    import resource

    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def run_child(name: str, source: Path, index_path: Path, max_mb: int, timeout: float) -> dict:
    command = [sys.executable, __file__, "--child", name, str(source), str(index_path)]
    child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    started = time.monotonic()
    while True:
        try:
            out, err = child.communicate(timeout=0.2)
            break
        except subprocess.TimeoutExpired:
            found = _memory(int(child._handle)) if sys.platform == "win32" else None
            over = found is not None and found.now / 1024 / 1024 > max_mb
            if over or time.monotonic() - started > timeout:
                child.kill()
                child.communicate()
                return {"stopped": "memory" if over else "time"}
    if child.returncode:
        return {"error": (err.strip().splitlines() or ["?"])[-1][:200]}
    return json.loads(out.strip().splitlines()[-1])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", default="small,medium,large,xlsx_medium")
    parser.add_argument("--stages", default=",".join(STAGES))
    parser.add_argument("--repeat", type=int, default=1, help="keep the fastest of N runs")
    parser.add_argument("--max-mb", type=int, default=1200)
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--child", nargs=3)
    args = parser.parse_args()
    if args.child:
        name, source, index_path = args.child
        stage(name, Path(source), Path(index_path))
        return
    results: dict = {}
    with tempfile.TemporaryDirectory(prefix="dataanalix-bench-") as folder:
        for size in args.sizes.split(","):
            source = generate(Path(folder), size)
            index_path = Path(folder) / f"{size}.sqlite"
            results[size] = {"file_mb": round(source.stat().st_size / 1024 / 1024, 1)}
            wanted = args.stages.split(",")
            if "index" not in wanted:
                run_child("index", source, index_path, args.max_mb, args.timeout)
            for name in (s for s in STAGES if s in wanted):
                runs = []
                for _ in range(args.repeat):
                    if name == "index":
                        index_path.unlink(missing_ok=True)
                    runs.append(run_child(name, source, index_path, args.max_mb, args.timeout))
                best = min(runs, key=lambda r: r.get("seconds", float("inf")))
                results[size][name] = best
                print(size, name, json.dumps(best), flush=True)
    if args.json:
        args.json.write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
