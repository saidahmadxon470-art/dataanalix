from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel

Mode = Literal["scripted", "real"]
Status = Literal["passed", "failed", "error"]


class EvaluationRunItem(BaseModel):
    id: UUID
    label: str
    mode: Mode
    provider: str
    model: str | None
    dataset_version: str
    passed: int
    total: int
    started_at: datetime
    finished_at: datetime


class Rate(BaseModel):
    value: float | None
    passed: int
    total: int
    interval: list[float] | None


class Threshold(BaseModel):
    metric: str
    minimum: float
    value: float | None
    ok: bool | None
    why: str


class EvaluationSummary(BaseModel):
    metrics: dict[str, Rate]
    breakdown: dict[str, dict[str, Rate]]
    errors: dict[str, int]
    performance: dict[str, Any]
    thresholds: list[Threshold]


class EvaluationRun(EvaluationRunItem):
    meta: dict[str, Any]
    summary: EvaluationSummary


class Check(BaseModel):
    name: str
    ok: bool
    detail: Any = None


class EvaluationResult(BaseModel):
    case_id: str
    case_version: int
    suite: str
    category: str
    language: str
    difficulty: str
    question: str
    status: Status
    checks: list[Check]
    detail: dict[str, Any]
    duration_ms: float


class Delta(BaseModel):
    base: float | None
    other: float | None
    delta: float | None


class EvaluationComparison(BaseModel):
    compared: int
    regressed: list[str]
    fixed: list[str]
    changed_case: list[str]
    only_base: list[str]
    only_other: list[str]
    metrics: dict[str, Delta]
    differences: dict[str, list[Any]]
