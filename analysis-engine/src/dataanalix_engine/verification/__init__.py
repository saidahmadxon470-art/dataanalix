"""Independent verification of a stored analysis result.

`verify` takes what the analytics engine stored for one run (its parameters, filters and
result) and the same data source, calculates the numbers again with a separate implementation
(`recompute`), compares, and runs cheap consistency checks that need no data. It reports one of:

- `verified`: every check passed and every part of the result was calculated again.
- `partially_verified`: nothing disagreed, but some parts could not be calculated again.
- `unverified`: nothing could be calculated again (an operation without a second implementation,
  a table too large for the limit, a timeout). Never reported as a success.
- `failed`: a number differs, the result is malformed, or its numbers contradict each other.

Nothing here edits the source, runs code from the data, or talks to an AI provider.
"""

import math
import time
from dataclasses import dataclass

from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.verification import recompute

VERSION = "1"
STATUSES = ("verified", "partially_verified", "unverified", "failed")


@dataclass(frozen=True)
class Limits:
    max_cells: int = 3_000_000  # rows x columns read; larger tables are left unverified
    seconds: float = 60


def _check(name, kind, outcome, *, code=None, compared=0, mismatches=(), more=0) -> dict:
    return {
        "name": name,
        "kind": kind,
        "outcome": outcome,
        "code": code,
        "compared": compared,
        "mismatches": list(mismatches),
        "more": more,
    }


def _violations(operation: str, data: dict, rows_used: int) -> list[str]:
    """Contradictions inside a stored result. Needs no data, so it is always run."""
    found: list[str] = []

    def need(condition: bool, code: str) -> None:
        if not condition:
            found.append(code)

    if operation == "summary":
        for item in data["columns"]:
            need(
                item["count"] + item["missing"] + item["invalid"] == rows_used,
                "summary_counts_do_not_add_up",
            )
            if item.get("min") is not None and item.get("max") is not None:
                low, high = item["min"], item["max"]
                need(low <= high, "min_above_max")
                for name in ("q1", "median", "q3", "mean"):
                    if item.get(name) is not None:
                        need(low - 1e-9 <= item[name] <= high + 1e-9, "statistic_outside_range")
    elif operation == "frequency":
        listed = sum(v["count"] for v in data["values"])
        need(listed + data["other_count"] == data["counted"], "frequency_counts_do_not_add_up")
    elif operation == "aggregate":
        listed = data["groups"]
        for m, spec in enumerate(data["measures"]):
            if spec["fn"] == "count":  # sums of negative numbers have no 0 to 100 share
                for share in (g["shares"][m] for g in listed if g["shares"][m] is not None):
                    need(-1e-9 <= share <= 100 + 1e-9, "share_out_of_range")
            if data["group_by"] and spec["fn"] == "count" and spec["column"] is None:
                if len(listed) == data["group_count"]:
                    need(sum(g["values"][m] for g in listed) == data["totals"][m], "group_sum")
    elif operation == "correlation":
        for pair in data["pairs"]:
            need(pair["r"] is None or abs(pair["r"]) <= 1 + 1e-9, "correlation_out_of_range")
            need(pair["n"] <= rows_used, "pairs_above_rows")
    elif operation == "distribution":
        counts = sum(b["count"] for b in data["histogram"])
        need(counts == data["count"], "histogram_does_not_add_up")
        if data["count"]:
            need(data["min"] <= data["mean"] <= data["max"] + 1e-9, "mean_outside_range")
    elif operation == "trend":
        periods = [s["period"] for s in data["series"]]
        need(periods == sorted(set(periods)), "periods_not_increasing")
        need(sum(s["rows"] for s in data["series"]) <= rows_used, "period_rows_above_total")
    elif operation == "ranking":
        top = [r["result"] for r in data["top"]]
        bottom = [r["result"] for r in data["bottom"]]
        need(top == sorted(top, reverse=True), "top_not_sorted")
        need(bottom == sorted(bottom), "bottom_not_sorted")
    return found


def _finite(value) -> bool:
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(_finite(v) for v in value.values())
    if isinstance(value, list):
        return all(_finite(v) for v in value)
    return True


def consistency(source, operation: str, stored: dict) -> list[dict]:
    checks = []
    used, total = stored.get("rows_used"), stored.get("rows_total")
    whole = all(isinstance(n, int) and not isinstance(n, bool) for n in (used, total))
    ok = whole and 0 <= used <= total and total == source.rows
    checks.append(
        _check(
            "row_counts", "consistency", "passed" if ok else "failed",
            code=None if ok else "row_counts_do_not_match_the_file",
        )
    )  # fmt: skip
    data = stored.get("data")
    if not isinstance(data, dict) or not _finite(data):
        checks.append(_check("result_shape", "consistency", "failed", code="malformed_result"))
        return checks
    try:
        problems = _violations(operation, data, used if whole else 0)
    except (KeyError, TypeError, ValueError, IndexError):
        checks.append(_check("result_shape", "consistency", "failed", code="malformed_result"))
        return checks
    checks.append(
        _check(
            "internal_consistency", "consistency", "failed" if problems else "passed",
            code=problems[0] if problems else None,
            mismatches=[{"path": p} for p in problems[:5]],
        )
    )  # fmt: skip
    return checks


def _status(checks: list[dict]) -> tuple[str, str | None]:
    failed = [c for c in checks if c["outcome"] == "failed"]
    if failed:
        return "failed", failed[0]["code"] or failed[0]["name"]
    again = [c for c in checks if c["kind"] == "recompute"]
    passed = [c for c in again if c["outcome"] == "passed"]
    skipped = [c for c in again if c["outcome"] == "skipped"]
    if again and not skipped:
        return "verified", None
    if passed:
        return "partially_verified", skipped[0]["code"]
    return "unverified", skipped[0]["code"] if skipped else "nothing_recalculated"


def build_report(checks: list[dict], started: float) -> dict:
    status, reason = _status(checks)
    return {
        "status": status,
        "reason": reason,
        "version": VERSION,
        "checks": checks,
        "duration_ms": round((time.perf_counter() - started) * 1000),
    }


def _from_parts(parts: dict) -> list[dict]:
    return [
        _check(
            f"recompute.{name}", "recompute", part.outcome(),
            code=part.skipped or ("mismatch" if part.bad else None),
            compared=part.compared, mismatches=part.bad, more=part.extra,
        )
        for name, part in parts.items()
    ]  # fmt: skip


def verify(
    source, operation: str, parameters: dict, filters, stored: dict, limits: Limits | None = None
) -> dict:
    """Never raises for a bad or unexpected result: that is a `failed` report."""
    started = time.perf_counter()
    limits = limits or Limits()
    parameters = {k: v for k, v in parameters.items() if v is not None}  # unset = the default
    checks = consistency(source, operation, stored)
    if any(c["outcome"] == "failed" for c in checks):
        return build_report(checks, started)  # no point calculating again from a broken result
    parts: dict = {}
    skip = None
    try:
        columns = recompute.needs(operation, parameters)
        table = recompute.Table(
            source, columns, filters, max_cells=limits.max_cells, seconds=limits.seconds
        )
        rows = parts.setdefault("rows", recompute.Part("rows"))
        rows.same("rows_used", stored["rows_used"], len(table))
        recompute.OPERATIONS[operation](table, parameters, stored["data"], parts)
    except recompute.Unsupported:
        skip = "unsupported_operation"
    except recompute.TooLarge:
        skip = "too_large"
    except recompute.TimedOut:
        skip = "timeout"
    except (AnalyticsError, KeyError, TypeError, ValueError, IndexError, AttributeError):
        checks.append(_check("recompute", "recompute", "failed", code="malformed_parameters"))
        return build_report(checks, started)
    except MemoryError:
        skip = "too_large"
    if skip:
        checks.append(_check("recompute", "recompute", "skipped", code=skip))
    else:
        checks += _from_parts(parts)
    return build_report(checks, started)


def verify_profile(source, stored: dict, limits: Limits | None = None) -> dict:
    """The duplicate-row count of a dataset profile, calculated again over every column."""
    started = time.perf_counter()
    limits = limits or Limits()
    try:
        rows, copies = recompute.duplicates(
            source, max_cells=limits.max_cells, seconds=limits.seconds
        )
    except recompute.TooLarge:
        return build_report(
            [_check("recompute", "recompute", "skipped", code="too_large")], started
        )
    except recompute.TimedOut:
        return build_report([_check("recompute", "recompute", "skipped", code="timeout")], started)
    part = recompute.Part("duplicates")
    try:
        part.same("rows", stored["rows"], rows)
        part.same("duplicate_rows", stored["duplicate_rows"], copies)
        part.check(
            "duplicate_percent",
            stored["duplicate_percent"],
            round(100 * copies / rows, 2) if rows else 0.0,
        )
    except (KeyError, TypeError):
        return build_report(
            [_check("recompute", "recompute", "failed", code="malformed_result")], started
        )
    return build_report(_from_parts({"duplicates": part}), started)
