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
)
_PERIODS = ["day", "week", "month", "quarter", "year", None]
_FUNCTIONS = ["count", "unique", "sum", "mean", "median", "min", "max", "variance", "std_dev"]
_OPS = [
    "eq", "ne", "in", "contains", "gt", "gte", "lt", "lte", "between", "is_missing", "not_missing",
]  # fmt: skip


def _nullable(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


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
        "kind": {"type": "string", "enum": list(KINDS)},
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
                "properties": {"column": _INT, "period": {"enum": _PERIODS}},
            },
        },
        "measures": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["fn", "column"],
                "properties": {"fn": {"enum": _FUNCTIONS}, "column": _nullable(_INT)},
            },
        },
        "period": {"enum": _PERIODS},
        "order": {"enum": ["asc", "desc", None]},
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
                    "op": {"enum": _OPS},
                    "values": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
    },
}
PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["status", "message", "objective", "assumptions", "steps"],
    "properties": {
        "status": {"enum": ["ready", "needs_clarification", "unsupported"]},
        "message": {"type": "string"},
        "objective": {"type": "string"},
        "assumptions": {"type": "array", "items": {"type": "string"}},
        "steps": {"type": "array", "items": _STEP},
    },
}


class Plan(BaseModel):
    """The model's plan as received: loosely typed, to be translated step by step."""

    status: Literal["ready", "needs_clarification", "unsupported"]
    message: str = Field(max_length=2000)
    steps: list[dict[str, Any]] = Field(max_length=20)
    objective: str = Field(default="", max_length=2000)
    assumptions: list[str] = Field(default=[], max_length=20)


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
        if item["op"] in ("in", "between"):
            value: Any = values
        elif item["op"] in ("is_missing", "not_missing"):
            value = None
        else:
            if not values:
                raise Rejected("bad_filter")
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
    else:
        raise Rejected("unsupported_kind")
    return body


def validate(request: dict) -> dict:
    """The request as the engine's own models read it. Anything else is refused."""
    try:
        return _request.validate_python(request).model_dump(exclude_none=True)
    except ValidationError:
        raise Rejected("invalid_step") from None
