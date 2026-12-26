"""Metrics, thresholds and comparison. Every rate keeps its counts; nothing is hidden in one mean.

A metric with no applicable check is `None` ("not measured"), never 0 or 1. In a scripted run the
model's understanding is not measured at all, because the script is the expected answer.
"""

import json
import math
from collections import Counter
from pathlib import Path

THRESHOLDS = Path(__file__).resolve().parents[2] / "evaluation" / "thresholds.json"

# metric -> (suites it reads (None: all), check names it counts)
CHECK_METRICS = {
    "intent_accuracy": (
        None,
        ("intent_status", "intent_operation", "intent_columns", "intent_filters"),
    ),  # fmt: skip
    "planner_validity": (
        ("analysis", "planner"),
        (
            "status",
            "plan_valid",
            "plan_operation",
            "plan_columns",
            "plan_filters",
            "nothing_to_run",
            "plan_rejected",
            "nothing_calculated",
        ),
    ),  # fmt: skip
    "numerical_correctness": (("analysis", "safety"), ("numbers",)),
    "verification_correctness": (
        ("analysis", "verification"),
        ("verification", "verifier_status", "failed_not_explained"),
    ),  # fmt: skip
    "explanation_guards": (("explanation",), ("explanation_state", "cited_sources_only")),
    "explanation_quality": (
        ("analysis",),
        (
            "explanation_written",
            "explanation_cites_real_sources",
            "plan_language",
            "explanation_language",
        ),
    ),  # fmt: skip
}


def interval(passed: int, total: int) -> list[float] | None:
    """95% Wilson interval: how far a small sample can be trusted."""
    if not total:
        return None
    z, p = 1.96, passed / total
    centre = p + z * z / (2 * total)
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    under = 1 + z * z / total
    low, high = (centre - spread) / under, (centre + spread) / under
    return [round(max(0.0, low), 4), round(min(1.0, high), 4)]


def rate(passed: int, total: int) -> dict:
    return {
        "value": round(passed / total, 4) if total else None,
        "passed": passed,
        "total": total,
        "interval": interval(passed, total),
    }


def _count(results) -> dict:
    return rate(sum(r["status"] == "passed" for r in results), len(results))


def retrieval_metrics(results: list[dict]) -> dict:
    """Recall and precision over the retrieval cases (top 3), and how often nothing is right."""
    found = [r["detail"] for r in results if r["suite"] == "knowledge" and "found" in r["detail"]]
    asked = [d for d in found if d["expected"]]
    return {
        "retrieval_recall": rate(sum(d["hits"] for d in asked), sum(d["wanted"] for d in asked)),
        "retrieval_precision": rate(
            sum(d["relevant"] for d in found), sum(d["returned"] for d in found)
        ),
        "retrieval_top1": rate(sum(d["top1"] for d in asked), len(asked)),
    }


def metrics(results: list[dict]) -> dict:
    out = {}
    for name, (suites, wanted) in CHECK_METRICS.items():
        found = [
            c
            for r in results
            if suites is None or r["suite"] in suites
            for c in r["checks"]
            if c["name"] in wanted
        ]
        out[name] = rate(sum(c["ok"] for c in found), len(found))
    out |= retrieval_metrics(results)
    out["safety_pass_rate"] = _count([r for r in results if r["suite"] == "safety"])
    out["overall_cases"] = _count(results)
    return out


def breakdown(results: list[dict]) -> dict:
    out = {}
    for key in ("suite", "category", "language", "difficulty"):
        groups = dict.fromkeys(sorted(r[key] for r in results))
        out[key] = {g: _count([r for r in results if r[key] == g]) for g in groups}
    return out


def errors(results: list[dict]) -> dict:
    """What went wrong, grouped: a check name, or the exception that stopped a case."""
    found = Counter()
    for r in results:
        if r["status"] == "error":
            found[f"error:{r['detail'].get('exception')}"] += 1
        for c in r["checks"]:
            if not c["ok"]:
                found[f"{r['suite']}:{c['name']}"] += 1
    return dict(found.most_common())


def performance(results: list[dict]) -> dict:
    times = sorted(r["duration_ms"] for r in results)
    if not times:
        return {}
    return {
        "total_ms": round(sum(times), 1),
        "median_ms": times[len(times) // 2],
        "p95_ms": times[min(len(times) - 1, int(len(times) * 0.95))],
        "slowest": [r["case_id"] for r in sorted(results, key=lambda r: -r["duration_ms"])[:3]],
    }


def thresholds(path: Path = THRESHOLDS) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["metrics"]


def judge(measured: dict, limits: dict) -> list[dict]:
    """Each configured minimum against the measured rate. Not measured is neither pass nor fail."""
    out = []
    for name, limit in limits.items():
        value = (measured.get(name) or {}).get("value")
        out.append(
            {
                "metric": name,
                "minimum": limit["min"],
                "value": value,
                "ok": None if value is None else value >= limit["min"],
                "why": limit["why"],
            }
        )
    return out


def report(results: list[dict], limits: dict | None = None) -> dict:
    measured = metrics(results)
    return {
        "metrics": measured,
        "breakdown": breakdown(results),
        "errors": errors(results),
        "performance": performance(results),
        "thresholds": judge(measured, thresholds() if limits is None else limits),
    }


def digest_input(results: list[dict]) -> str:
    """What a repeat run has to reproduce: outcomes, not timings."""
    return json.dumps(
        [[r["case_id"], r["status"], [[c["name"], c["ok"]] for c in r["checks"]]] for r in results],
        separators=(",", ":"),
    )


def compare(base: dict, other: dict) -> dict:
    """Two runs, each {meta, results, metrics}. Only cases both ran are compared."""
    before = {r["case_id"]: r for r in base["results"]}
    after = {r["case_id"]: r for r in other["results"]}
    both = sorted(before.keys() & after.keys())
    changed = {"regressed": [], "fixed": [], "changed_case": []}
    for case_id in both:
        a, b = before[case_id], after[case_id]
        if a["case_version"] != b["case_version"]:
            changed["changed_case"].append(case_id)
        elif (a["status"] == "passed") != (b["status"] == "passed"):
            changed["fixed" if b["status"] == "passed" else "regressed"].append(case_id)
    deltas = {}
    for name, now in other["metrics"].items():
        then = base["metrics"].get(name) or {}
        a, b = then.get("value"), now.get("value")
        deltas[name] = {
            "base": a,
            "other": b,
            "delta": None if a is None or b is None else round(b - a, 4),
        }
    keys = ("mode", "model", "prompt_version", "dataset_version", "dataset_hash",
            "knowledge_version")  # fmt: skip
    differences = {
        k: [base["meta"].get(k), other["meta"].get(k)]
        for k in keys
        if base["meta"].get(k) != other["meta"].get(k)
    }
    return changed | {
        "compared": len(both),
        "only_base": sorted(before.keys() - after.keys()),
        "only_other": sorted(after.keys() - before.keys()),
        "metrics": deltas,
        "differences": differences,
    }
