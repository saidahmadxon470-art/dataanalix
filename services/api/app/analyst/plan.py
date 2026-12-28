"""What the model may ask for, and how a request becomes one engine operation.

The model never writes code, SQL or expressions. It fills in a fixed form (`PLAN_SCHEMA`);
each step is translated here into one of the engine's own request shapes and checked against
the same models the public analysis endpoint uses. Anything outside them is dropped.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from app.schemas.analytics import AnalysisRequest

MAX_STEPS = 5
KINDS = (
    "summary",
    "frequency",
    "aggregate",
    "ranking",
    "compare",
    "trend",
    "correlation",
    "distribution",
    "duplicates",
    "rows",
)
_PERIODS = ["day", "week", "month", "quarter", "year"]
_FUNCTIONS = ["count", "unique", "sum", "mean", "median", "min", "max", "variance", "std_dev"]
_OPS = [
    "eq", "ne", "in", "contains", "gt", "gte", "lt", "lte", "between", "is_missing", "not_missing",
]  # fmt: skip


def _nullable(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


def _one_of(values) -> dict:
    """Providers want the type of a list of values said as well, and null kept out of the list."""
    return {"type": "string", "enum": list(values)}


_INT = {"type": "integer"}
_STEP = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "kind",
        "title",
        "why",
        "columns",
        "column",
        "group_by",
        "measures",
        "period",
        "order",
        "limit",
        "first",
        "second",
        "filters",
    ],  # fmt: skip
    "properties": {
        "kind": _one_of(KINDS),
        "title": {"type": "string"},
        "why": {"type": "string"},
        "columns": {"type": "array", "items": _INT},
        "column": _nullable(_INT),
        "group_by": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["column", "period"],
                "properties": {"column": _INT, "period": _nullable(_one_of(_PERIODS))},
            },
        },
        "measures": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["fn", "column"],
                "properties": {"fn": _one_of(_FUNCTIONS), "column": _nullable(_INT)},
            },
        },
        "period": _nullable(_one_of(_PERIODS)),
        "order": _nullable(_one_of(["asc", "desc"])),
        "limit": _nullable(_INT),
        "first": _nullable({"type": "string"}),
        "second": _nullable({"type": "string"}),
        "filters": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["column", "op", "values"],
                "properties": {
                    "column": _INT,
                    "op": _one_of(_OPS),
                    "values": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
    },
}
# What a name in the steps is also called. The table may have it in another language, and the model
# is not told what the table has.
_NAME = {
    "type": "object",
    "additionalProperties": False,
    "required": ["written", "also"],
    "properties": {
        "written": {"type": "string"},
        "also": {"type": "array", "items": {"type": "string"}},
    },
}
PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["status", "message", "objective", "assumptions", "steps", "names"],
    "properties": {
        "status": _one_of(["ready", "needs_clarification", "unsupported"]),
        "message": {"type": "string"},
        "objective": {"type": "string"},
        "assumptions": {"type": "array", "items": {"type": "string"}},
        "steps": {"type": "array", "items": _STEP},
        "names": {"type": "array", "items": _NAME},
    },
}


class Plan(BaseModel):
    """The model's plan as received: loosely typed, to be translated step by step."""

    status: Literal["ready", "needs_clarification", "unsupported"]
    message: str = Field(max_length=2000)
    steps: list[dict[str, Any]] = Field(max_length=20)
    objective: str = Field(default="", max_length=2000)
    assumptions: list[str] = Field(default=[], max_length=20)
    names: list[Any] = []  # read by `matching.synonyms`, which leaves out what makes no sense


class Rejected(Exception):
    """A step the engine has no operation for; `reason` is a short code for the reply."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


_request = TypeAdapter(AnalysisRequest)


def parse(data: Any) -> Plan:
    return Plan.model_validate(data)


def _measure(step: dict, position: int = 0) -> dict:
    measures = step.get("measures") or []
    if len(measures) <= position:
        raise Rejected("missing_measure")
    measure = measures[position]
    return {"fn": measure["fn"]} | (
        {} if measure.get("column") is None else {"column": measure["column"]}
    )


def _filters(step: dict) -> list[dict]:
    out = []
    for item in step.get("filters") or []:
        values = item.get("values") or []
        if item["op"] in ("is_missing", "not_missing"):
            value: Any = None
        elif not values or (item["op"] == "between" and len(values) != 2):
            raise Rejected("bad_filter")
        elif item["op"] in ("in", "between") or (item["op"] == "contains" and len(values) > 1):
            value = values
        else:
            value = values[0]
        out.append(
            {"column": item["column"], "op": item["op"]}
            | ({} if value is None else {"value": value})
        )
    return out


def _key(item: dict) -> int | dict:
    return item["column"] if item.get("period") is None else dict(item)


def to_request(step: dict, sheet: int) -> dict | None:
    """One engine request (as a dict), or None for steps answered from the profile."""
    kind = step["kind"]
    if kind == "duplicates":
        return None
    column = step.get("column")
    limit = step.get("limit")
    body: dict[str, Any] = {"sheet": sheet, "filters": _filters(step)}
    if kind == "summary":
        columns = step.get("columns") or ([] if column is None else [column])
        body |= {"operation": "summary", "columns": columns}
    elif kind == "frequency":
        body |= {"operation": "frequency", "column": column}
        if limit:
            body["limit"] = limit
    elif kind == "aggregate" and step.get("per") is not None:
        body |= {
            "operation": "ratio",
            "numerator": _measure(step),
            "denominator": {"fn": "unique", "column": step["per"]},
            "group_by": [_key(g) for g in step.get("group_by") or []],
        }
        body |= {name: step[name] for name in ("order", "limit") if step.get(name)}
    elif kind == "aggregate":
        body |= {
            "operation": "aggregate",
            "group_by": [_key(g) for g in step.get("group_by") or []],
            "measures": [_measure(step, i) for i in range(len(step.get("measures") or []))],
        }
        if step.get("order"):
            body["order"] = step["order"]
            body["sort_by"] = 0
        if limit:
            body["limit"] = limit
    elif kind == "ranking":
        body |= {"operation": "ranking", "category": column, "measure": _measure(step)}
        if limit:
            body["n"] = limit
    elif kind == "compare":
        body |= {
            "operation": "compare",
            "column": column,
            "first": step.get("first"),
            "second": step.get("second"),
            "measure": _measure(step),
        }
        if step.get("period"):
            body["period"] = step["period"]
    elif kind == "trend":
        body |= {
            "operation": "trend",
            "column": column,
            "measure": _measure(step) if step.get("measures") else {"fn": "count"},
        }
        if step.get("period"):
            body["period"] = step["period"]
    elif kind == "correlation":
        body |= {"operation": "correlation", "columns": step.get("columns") or []}
    elif kind == "distribution":
        body |= {"operation": "distribution", "column": column}
    elif kind == "rows":
        body |= {"operation": "rows", "columns": step.get("columns") or []}
        if limit:
            body["limit"] = limit
    else:
        raise Rejected("unsupported_kind")
    return body


def validate(request: dict) -> dict:
    """The request as the engine's own models read it. Anything else is refused."""
    try:
        return _request.validate_python(request).model_dump(exclude_none=True)
    except ValidationError:
        raise Rejected("invalid_step") from None
