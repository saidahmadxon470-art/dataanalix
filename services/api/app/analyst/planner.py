"""Phase 15: the analysis plan, built and checked before anything is calculated.

The model fills in a fixed form. Here that form becomes an `AnalysisPlan`: typed steps, the
dataset columns each one needs, the engine request each one becomes, and every reason a step
cannot run (a column that does not exist, a text column used as a number, a column with no
values). The same checks run again when a saved plan is confirmed, so planning and execution
share one path and a plan can never run with more than it showed.

Nothing here calculates. Calculating is `analyst.service`, through the Phase 10 engine.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field, StrictInt, ValidationError

from app.analyst import plan as forms
from app.analyst.context import clean

VERSION = 1
MAX_STEPS = 5
CONFIRM_FROM_STEPS = 4  # a plan this long is shown first, even without being asked
NUMERIC = {"integer", "decimal"}
DATES = {"date", "datetime"}
NEEDS_NUMBER = {"sum", "mean", "median", "variance", "std_dev"}
OUTPUT = {
    "summary": "statistics",
    "frequency": "value_counts",
    "aggregate": "grouped_table",
    "ranking": "ranking",
    "compare": "comparison",
    "trend": "time_series",
    "correlation": "correlations",
    "distribution": "distribution",
    "duplicates": "duplicate_count",
}


class _Group(BaseModel):
    column: StrictInt = Field(ge=0, le=10_000)
    period: Literal["day", "week", "month", "quarter", "year"] | None = None


class _Measure(BaseModel):
    fn: Literal["count", "unique", "sum", "mean", "median", "min", "max", "variance", "std_dev"]
    column: StrictInt | None = Field(default=None, ge=0, le=10_000)


class _Filter(BaseModel):
    column: StrictInt = Field(ge=0, le=10_000)
    op: Literal[
        "eq", "ne", "in", "contains", "gt", "gte", "lt", "lte", "between", "is_missing",
        "not_missing",
    ]  # fmt: skip
    values: list[str] = Field(default=[], max_length=50)


class StepSpec(BaseModel):
    """One step as the model may ask for it. Unknown fields are ignored, never passed on."""

    kind: Literal[
        "summary", "frequency", "aggregate", "ranking", "compare", "trend", "correlation",
        "distribution", "duplicates",
    ]  # fmt: skip
    title: str = Field(default="", max_length=400)
    why: str = Field(default="", max_length=1000)
    columns: list[StrictInt] = Field(default=[], max_length=50)
    column: StrictInt | None = Field(default=None, ge=0, le=10_000)
    group_by: list[_Group] = Field(default=[], max_length=10)
    measures: list[_Measure] = Field(default=[], max_length=10)
    period: Literal["day", "week", "month", "quarter", "year"] | None = None
    order: Literal["asc", "desc"] | None = None
    limit: StrictInt | None = Field(default=None, ge=1, le=1000)
    first: str | None = Field(default=None, max_length=200)
    second: str | None = Field(default=None, max_length=200)
    filters: list[_Filter] = Field(default=[], max_length=10)


def used_columns(request: dict) -> list[int]:
    """Column positions an engine request refers to, in order of first use."""
    found: list[int] = []

    def visit(key: str, value: Any) -> None:
        if isinstance(value, bool):
            return
        if isinstance(value, int) and key in ("column", "category", "rows", "group_by"):
            found.append(value)
        elif isinstance(value, list):
            for item in value:
                visit(key if key != "columns" else "column", item)
        elif isinstance(value, dict):
            for name, item in value.items():
                visit(name, item)

    for key, value in request.items():
        if key != "sheet":
            visit(key, value)
    return list(dict.fromkeys(found))


def _references(spec: StepSpec) -> list[int]:
    refs = [*spec.columns, *(g.column for g in spec.group_by), *(f.column for f in spec.filters)]
    refs += [m.column for m in spec.measures if m.column is not None]
    if spec.column is not None:
        refs.append(spec.column)
    return list(dict.fromkeys(refs))


def _measured(spec: StepSpec) -> list[tuple[str, int]]:
    """(function, column) pairs that read a column's values."""
    return [(m.fn, m.column) for m in spec.measures if m.column is not None]


def check(spec: StepSpec, columns: list[dict], stats: list[dict], has_profile: bool) -> list[str]:
    """Why this step cannot run on this dataset: short codes, empty when it can."""
    issues: list[str] = []
    count = len(columns)
    refs = _references(spec)
    if any(i >= count for i in refs):
        return ["unknown_column"]

    def kind_of(i: int) -> str:
        return columns[i]["type"]

    def need(condition: bool, code: str) -> None:
        if not condition and code not in issues:
            issues.append(code)

    k = spec.kind
    if k == "duplicates":
        need(has_profile, "profile_not_ready")
        return issues
    if k in ("frequency", "distribution", "trend", "compare", "ranking"):
        need(spec.column is not None, "missing_column")
    for fn, i in _measured(spec):
        need(fn not in NEEDS_NUMBER or kind_of(i) in NUMERIC, "not_numeric")
    for g in spec.group_by:
        need(g.period is None or kind_of(g.column) in DATES, "not_date")
    if k == "trend" and spec.column is not None:
        need(kind_of(spec.column) in DATES, "not_date")
    if k == "compare" and spec.period and spec.column is not None:
        need(kind_of(spec.column) in DATES, "not_date")
    if k == "distribution" and spec.column is not None:
        need(kind_of(spec.column) in NUMERIC, "not_numeric")
    if k == "correlation":
        need(len(spec.columns) >= 2, "needs_two_columns")
        need(all(kind_of(i) in NUMERIC for i in spec.columns), "not_numeric")
    if stats:  # a column with no values at all is missing data, not a result of zero
        wanted = [i for _, i in _measured(spec)]
        wanted += spec.columns if k == "correlation" else []
        wanted += (
            [spec.column] if spec.column is not None and k in ("distribution", "trend") else []
        )
        for i in wanted:
            if i < len(stats) and stats[i].get("missing") == stats[i].get("rows", -1):
                need(False, "no_data")
    return issues


def _blocked(raw: Any, n: int, issues: list[str]) -> dict:
    kind = raw.get("kind") if isinstance(raw, dict) else None
    return {
        "n": n,
        "kind": kind if kind in forms.KINDS else "unknown",
        "title": clean(raw.get("title") or "", 120) if isinstance(raw, dict) else "",
        "why": clean(raw.get("why") or "", 300) if isinstance(raw, dict) else "",
        "operation": None,
        "expected_output": None,
        "columns": [],
        "parameters": {},
        "filters": [],
        "issues": issues,
        "spec": None,
    }


def step_from(raw: Any, n: int, sheet: int, columns: list[dict], stats: list[dict], profile: bool):
    """One planned step, with the reasons it cannot run (if any) in `issues`."""
    if not isinstance(raw, dict) or raw.get("kind") not in forms.KINDS:
        return _blocked(raw, n, ["unsupported_kind"])
    try:
        spec = StepSpec.model_validate(raw)
    except ValidationError:
        return _blocked(raw, n, ["invalid_step"])
    names = [clean(c["name"]) for c in columns]
    issues = check(spec, columns, stats, profile)
    request: dict | None = None
    if not issues:
        try:
            request = forms.to_request(spec.model_dump(), sheet)
            if request is not None:
                request = forms.validate(request)
        except forms.Rejected as exc:
            issues = [exc.reason]
    refs = (
        used_columns(request)
        if request
        else ([] if spec.kind == "duplicates" else _references(spec))
    )
    step = {
        "n": n,
        "kind": spec.kind,
        "title": clean(spec.title or spec.kind, 120),
        "why": clean(spec.why, 300),
        "operation": "profile" if spec.kind == "duplicates" else (request or {}).get("operation"),
        "expected_output": OUTPUT[spec.kind],
        "columns": [names[i] for i in refs if i < len(names)],
        "parameters": {},
        "filters": [],
        "issues": issues,
        "spec": spec.model_dump(),
    }
    if request:
        step["parameters"] = {
            k: v for k, v in request.items() if k not in ("operation", "sheet", "filters")
        }
        step["filters"] = request.get("filters", [])
    return step


def _validation(issues: set[str], limits: list[str]) -> list[dict]:
    groups = {
        "operations_allowed": {"unsupported_kind", "invalid_step"},
        "columns_exist": {"unknown_column", "missing_column"},
        "types_compatible": {"not_numeric", "not_date", "needs_two_columns"},
        "data_available": {"no_data", "profile_not_ready"},
    }
    checks = [{"check": name, "ok": not issues & codes} for name, codes in groups.items()]
    return [*checks, {"check": "within_limits", "ok": "steps_cut" not in limits}]


def build(
    *, question: str, chosen: forms.Plan, dataset: dict, version: str, sheet: int,
    columns: list[dict], stats: list[dict], profile: bool, review: bool,
) -> dict:  # fmt: skip
    """The whole plan, from the model's form. `status` is the model's, or 'unsupported'."""
    steps = [
        step_from(raw, n, sheet, columns, stats, profile)
        for n, raw in enumerate(chosen.steps[:MAX_STEPS], start=1)
    ]
    issues = {code for s in steps for code in s["issues"]}
    runnable = [s for s in steps if not s["issues"]]
    used = list(dict.fromkeys(c for s in steps if not s["issues"] for c in s["columns"]))
    limits = []
    if len(chosen.steps) > MAX_STEPS:
        limits.append("steps_cut")
    if not profile:
        limits.append("profile_missing")
    if steps and len(runnable) < len(steps):
        limits.append("partial")
    status = chosen.status if chosen.status != "ready" or steps else "unsupported"
    reason = None
    if status == "ready" and runnable:
        if review:
            reason = "requested"
        elif len(steps) >= CONFIRM_FROM_STEPS:
            reason = "many_steps"
        elif len(runnable) < len(steps):
            reason = "partial"
    return {
        "version": VERSION,
        "status": status,
        "question": clean(question, 1000),
        "objective": clean(chosen.objective, 400),
        "dataset": {"id": str(dataset["id"]), "name": clean(dataset["name"], 120),
                    "version": version, "sheet": sheet, "sha": dataset["content_sha256"]},
        "columns": used,
        "steps": steps,
        "validation": _validation(issues, limits),
        "assumptions": [clean(a, 300) for a in chosen.assumptions[:6] if clean(a, 300)],
        "limitations": limits,
        "needs_confirmation": reason is not None,
        "confirmation_reason": reason,
    }  # fmt: skip
