"""Phase 15: the analysis plan, built and checked before anything is calculated.

The model fills in a fixed form. Here that form becomes an `AnalysisPlan`: typed steps, the
dataset columns each one needs, the engine request each one becomes, and every reason a step
cannot run (a column that does not exist, a text column used as a number, a column with no
values). The same checks run again when a saved plan is confirmed, so planning and execution
share one path and a plan can never run with more than it showed.

A name in a step is written as the table writes it (`matching`), also when the table has it in
another language. The names that the table does not have become `choices`, and the plan waits until
the person has picked. What a step will count is told from its request (`counted`), beside the title
that the model gave it.

Nothing here calculates. Calculating is `analyst.service`, through the Phase 10 engine.
"""

import re
from collections.abc import Callable, Sequence
from functools import partial
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    StrictInt,
    ValidationError,
    model_validator,
)

from app.analyst import average, counted, matching, receipts
from app.analyst import plan as forms
from app.analyst import profit as profits
from app.analyst.context import clean

VERSION = 3
MAX_STEPS = 5
CONFIRM_FROM_STEPS = 4  # a plan this long is shown first, even without being asked
NUMERIC = {"integer", "decimal"}
DATES = {"date", "datetime"}
NEEDS_NUMBER = {"sum", "mean", "median", "variance", "std_dev"}
NEEDS_COLUMN = {"frequency", "distribution", "trend", "compare", "ranking"}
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
    "rows": "row_list",
}
# A list of rows is kept with the answer, so it stays small: so many rows of so many columns.
ROWS_SHOWN, ROW_COLUMNS = 30, 6


# How the sides of a comparison are written when they are periods.
_WRITTEN = {
    "year": r"\d{4}",
    "quarter": r"\d{4}-Q[1-4]",
    "month": r"\d{4}-\d\d",
    "week": r"\d{4}-W\d\d",
    "day": r"\d{4}-\d\d-\d\d",
}


def _without_null(value):
    return [item for item in value if item is not None] if isinstance(value, list) else value


# The prompt allows null for a field that the operation does not read, a list among them. In a list
# of columns it names none.
_NullIsEmpty = BeforeValidator(lambda value: [] if value is None else value)
_NullIsNoColumn = BeforeValidator(_without_null)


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
    values: Annotated[list[str], _NullIsEmpty] = Field(default=[], max_length=100)


class StepSpec(BaseModel):
    """One step as the model may ask for it. Unknown fields are ignored, never passed on."""

    kind: Literal[
        "summary", "frequency", "aggregate", "ranking", "compare", "trend", "correlation",
        "distribution", "duplicates", "rows",
    ]  # fmt: skip
    title: str = Field(default="", max_length=400)
    why: str = Field(default="", max_length=1000)
    columns: Annotated[list[StrictInt], _NullIsEmpty, _NullIsNoColumn] = Field(
        default=[], max_length=50
    )
    column: StrictInt | None = Field(default=None, ge=0, le=10_000)
    group_by: Annotated[list[_Group], _NullIsEmpty] = Field(default=[], max_length=10)
    measures: Annotated[list[_Measure], _NullIsEmpty] = Field(default=[], max_length=10)
    period: Literal["day", "week", "month", "quarter", "year"] | None = None
    order: Literal["asc", "desc"] | None = None
    limit: StrictInt | None = Field(default=None, ge=1, le=1000)
    first: str | None = Field(default=None, max_length=200)
    second: str | None = Field(default=None, max_length=200)
    filters: Annotated[list[_Filter], _NullIsEmpty] = Field(default=[], max_length=10)
    # The sum is divided by how many different values this column has. The form that the model fills
    # in has no such field: `receipts` puts it in.
    per: StrictInt | None = Field(default=None, ge=0, le=10_000)

    @model_validator(mode="after")
    def _column_from_its_neighbour(self):
        """A category that was written as the only group, or as the only column that is not
        measured, is still the category. Two of them would be a guess, and so would a period."""
        if self.column is None and self.kind in NEEDS_COLUMN:
            measured = {m.column for m in self.measures}
            given = [g.column for g in self.group_by] or [
                c for c in self.columns if c not in measured
            ]
            if len(given) == 1 and not any(g.period for g in self.group_by):
                self.column = given[0]
        return self

    @model_validator(mode="after")
    def _empty_cells_are_counted_as_rows(self):
        """Counting a column skips its empty cells, so among the rows where it is empty the count
        is always 0. "How many scores are missing?" means those rows."""
        empty = {f.column for f in self.filters if f.op == "is_missing"}
        for measure in self.measures:
            if measure.fn == "count" and measure.column in empty:
                measure.column = None
        return self


def _written_as(side: str) -> str | None:
    return next((p for p, how in _WRITTEN.items() if re.fullmatch(how, side)), None)


def _in_its_years(stats: list[dict], date: int, years: list[str]) -> bool:
    """Whether the dates may have one of these years: "2020" may be a price too, or the year that
    a car was made in."""
    known = stats[date].get("date") if date < len(stats) else None
    return not known or any(known["min"][:4] <= year <= known["max"][:4] for year in years)


def _on_its_date(spec: StepSpec, columns: list[dict], stats: list[dict]) -> None:
    """A period is one of a date. A comparison or a trend that forgot its column, or named the
    measured one there, has one meaning if there is one column of dates that it can mean; and
    "2026-10" and "2026-11" are months, also when nothing says so."""
    dates = [i for i, column in enumerate(columns) if column["type"] in DATES]
    if spec.column in dates:
        meant = [spec.column]
    elif spec.column is None or spec.column in [m.column for m in spec.measures]:
        meant = [i for i in _references(spec) if i in dates] or dates
    else:
        return  # a category
    if spec.kind not in ("compare", "trend") or len(meant) != 1:
        return
    if spec.kind == "compare":
        sides = [(side or "").strip() for side in (spec.first, spec.second)]
        first, second = map(_written_as, sides)
        if first is None or second is None:
            return
        if spec.period is None:
            numbers = [i for i, column in enumerate(columns) if column["type"] in NUMERIC]
            if first != second or spec.column not in [None, *dates, *numbers]:
                return  # text may have "2026-10" in it, and a number is never written so
            if first == "day" and all(side.endswith("-01") for side in sides):
                return  # the first days of two months may stand for the months
            if first == "year" and spec.column not in dates:
                if not _in_its_years(stats, meant[0], sides):
                    return
            spec.period = first
    spec.column = meant[0]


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
    refs += [at for at in (spec.column, spec.per) if at is not None]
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
    if k in NEEDS_COLUMN:
        need(spec.column is not None, "missing_column")
    for fn, i in _measured(spec):
        # The number of a receipt is a name: 1 008 and 1 010 do not make 1 009 on average.
        number = kind_of(i) in NUMERIC and columns[i].get("role") != "receipt"
        need(fn not in NEEDS_NUMBER or number, "not_numeric")
    for g in spec.group_by:
        need(g.period is None or kind_of(g.column) in DATES, "not_date")
    if k == "trend" and spec.column is not None:
        need(kind_of(spec.column) in DATES, "not_date")
    if k == "compare" and spec.period and spec.column is not None:
        need(kind_of(spec.column) in DATES, "not_date")
    # "Revenue by revenue" runs, and its answer reads as if it were right. No question means it.
    rows_by = {g.column for g in spec.group_by if not g.period}
    if k in ("ranking", "compare") and not spec.period:
        rows_by.add(spec.column)
    added = {i for fn, i in _measured(spec) if fn in NEEDS_NUMBER and kind_of(i) in NUMERIC}
    need(rows_by.isdisjoint(added), "same_column")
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
        "names": [],
        "counted": None,
        "missing": [],
        "issues": issues,
        "spec": None,
    }


def step_from(
    raw: Any,
    n: int,
    sheet: int,
    columns: list[dict],
    stats: list[dict],
    profile: bool,
    look: matching.Look | None = None,
    picks: matching.Picks | None = None,
    others: matching.Others | None = None,
    mends: Sequence[Callable[[StepSpec], None]] = (),
):
    """One planned step, with the reasons it cannot run (if any) in `issues`, what its names were
    read as in `names`, and those that the table does not have in `missing`. A step that waits for
    the person is kept as the model wrote it (`spec`), and is read once more with what is picked:
    before that nobody can say what it will count (`counted`). `mends` put in what the question
    tells and the step forgot."""
    if not isinstance(raw, dict) or raw.get("kind") not in forms.KINDS:
        return _blocked(raw, n, ["unsupported_kind"])
    try:
        spec = StepSpec.model_validate(raw)
    except ValidationError:
        return _blocked(raw, n, ["invalid_step"])
    _on_its_date(spec, columns, stats)
    for mend in mends:
        mend(spec)
    if spec.kind == "rows":
        spec.columns = (spec.columns or list(range(len(columns))))[:ROW_COLUMNS]
        spec.limit = min(spec.limit or ROWS_SHOWN, ROWS_SHOWN)
    names = [clean(c["name"]) for c in columns]
    issues = check(spec, columns, stats, profile)
    request: dict | None = None
    read: list[dict] = []
    missing: list[dict] = []
    asked = spec.model_dump()
    if not issues:
        settled = matching.Settled(spec, look, picks or {}, others or {})
        read, missing = settled.read, settled.missing
        try:
            request = forms.to_request(spec.model_dump(), sheet)
            if request is not None:
                request = forms.validate(request)
        except forms.Rejected as exc:
            issues, read, missing = [exc.reason], [], []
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
        "names": [{"column": names[item["at"]], **item} for item in read],
        "counted": None if issues or missing else counted.of(request, columns),
        "missing": missing,
        "issues": issues,
        "spec": asked if missing else spec.model_dump(),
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
        "types_compatible": {"not_numeric", "not_date", "needs_two_columns", "same_column"},
        "data_available": {"no_data", "profile_not_ready", "unknown_names"},
    }
    checks = [{"check": name, "ok": not issues & codes} for name, codes in groups.items()]
    return [*checks, {"check": "within_limits", "ok": "steps_cut" not in limits}]


def _forgotten(question: str, steps: list[dict], columns: list[dict]) -> list:
    """What the question tells and the steps forgot, each as something that puts it in."""
    mends = []
    if at := profits.forgotten(question, steps, columns):
        mends.append(partial(profits.put_in, at=at, losing=profits.only_loss(question)))
    if asked := average.asked(question):
        own = average.of_rows(columns)
        date, *others = [i for i, c in enumerate(columns) if c["type"] in DATES] or [None]
        date = None if others else date
        mends.append(partial(average.put_in, asked=asked, own=own, date=date))
    roles = {column.get("role"): at for at, column in enumerate(columns)}
    if "receipt" in roles and receipts.asked(question):
        money = receipts.of_money(question)
        sold = average.of_rows(columns) if money else {roles.get("quantity")} - {None}
        mends.append(
            partial(
                receipts.put_in, receipt=roles["receipt"], sold=sold,
                sales=roles.get("sales") if money else None,
            )
        )  # fmt: skip
    return mends


def _once(steps: list[dict]) -> list[dict]:
    """The steps without those that calculate the same as another. Of an average that was asked
    for, "the best one" is the same as all of them, put in order: the longer list is kept."""

    def wanted(step: dict) -> tuple | None:
        given = step["parameters"]
        if (step["counted"] or {}).get("average"):
            given = {k: v for k, v in given.items() if k != "limit"}
        return None if step["issues"] else (step["operation"], given, step["filters"])

    kept: list[dict] = []
    for step in steps:
        same = [at for at, s in enumerate(kept) if wanted(s) and wanted(s) == wanted(step)]
        if not same:
            kept.append(step)
        elif step["parameters"].get("limit", 0) > kept[same[0]]["parameters"].get("limit", 0):
            kept[same[0]] = step
    return [step | {"n": n} for n, step in enumerate(kept, start=1)]


def build(
    *, question: str, chosen: forms.Plan, dataset: dict, version: str, sheet: int,
    columns: list[dict], stats: list[dict], profile: bool, review: bool,
    look: matching.Look | None = None,
) -> dict:  # fmt: skip
    """The whole plan, from the model's form. `status` is the model's, or 'unsupported'. Without
    `look` the names in it stay as the model wrote them."""
    if chosen.status != "ready":
        look = None
    synonyms = matching.synonyms(chosen.names)
    others = matching.others_of(synonyms)

    def read(*mends: Callable[[StepSpec], None]) -> list[dict]:
        return [
            step_from(raw, n, sheet, columns, stats, profile, look, others=others, mends=mends)
            for n, raw in enumerate(chosen.steps[:MAX_STEPS], start=1)
        ]

    steps = read()
    if mends := _forgotten(question, steps, columns):
        steps = _once(average.mark(question, read(*mends)))
    missing = [item for s in steps for item in s["missing"]]
    if len({(item["at"], item["key"]) for item in missing}) > matching.MAX_CHOICES:
        for s in steps:  # nobody answers so many questions
            if s["missing"]:
                s |= {"issues": ["unknown_names"], "missing": [], "spec": None}
        missing = []
    choices = matching.choices(missing, [clean(c["name"]) for c in columns], look, others)
    issues = {code for s in steps for code in s["issues"]}
    runnable = [s for s in steps if not s["issues"]]
    used = list(dict.fromkeys(c for s in steps if not s["issues"] for c in s["columns"]))
    limits = []
    if len(chosen.steps) > MAX_STEPS:
        limits.append("steps_cut")
    if "profile_not_ready" in issues:  # it matters only to the question that needs it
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
        elif choices:
            reason = "name_missing"
    return {
        "version": VERSION,
        "status": status,
        "question": clean(question, 1000),
        "objective": clean(chosen.objective, 400),
        "dataset": {"id": str(dataset["id"]), "name": clean(dataset["name"], 120),
                    "version": version, "sheet": sheet, "sha": dataset["content_sha256"]},
        "columns": used,
        "steps": steps,
        "choices": choices,
        "synonyms": synonyms if choices else [],
        "validation": _validation(issues, limits),
        "assumptions": [clean(a, 300) for a in chosen.assumptions[:6] if clean(a, 300)],
        "limitations": limits,
        "needs_confirmation": reason is not None,
        "confirmation_reason": reason,
    }  # fmt: skip


def confirmed(
    saved: dict, picks: list[int], *, sheet: int, columns: list[dict], stats: list[dict],
    profile: bool, look: matching.Look,
) -> list[dict] | None:  # fmt: skip
    """The steps of a saved plan, checked again, with the names that the person picked: positions
    in the options, one for each of the plan's `choices`. None when the table is read otherwise
    now than when the plan was made."""
    others = matching.others_of(saved.get("synonyms", []))
    names = matching.picked(saved.get("choices", []), picks, look, others)
    if names is None:
        return None
    steps = []
    for step in saved["steps"]:
        if step.get("spec"):
            waited = bool(step.get("missing"))
            again = step_from(
                step["spec"], step["n"], sheet, columns, stats, profile,
                look if waited else None, names, others,
            )  # fmt: skip
            if again["missing"]:
                return None
            # The names of a step that did not wait were settled when the plan was made.
            step = again if waited else again | {"names": step.get("names", [])}
        steps.append(step)
    return average.mark(saved["question"], steps)
