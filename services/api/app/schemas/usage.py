"""Usage and limits: what a user sees, and what an administrator changes."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.common import Input

Metric = Literal[
    "ai_requests",
    "ai_tokens",
    "analyses",
    "reports",
    "uploads",
    "upload_bytes",
    "file_bytes",
    "projects",
    "datasets",
]
Period = Literal["day", "month", "total", "each"]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class UsagePlan(BaseModel):
    id: str
    name: str


class UsageLimit(BaseModel):
    metric: Metric
    period: Period
    kind: Literal["window", "total", "each"]
    unit: str
    used: int | None  # None for a per-file cap
    limit: int | None  # None: no limit
    remaining: int | None
    resets_at: datetime | None  # only for day and month windows (UTC)
    source: Literal["plan", "override"]


class UsageModel(BaseModel):
    provider: str | None
    model: str | None
    requests: int
    input_tokens: int
    output_tokens: int
    cost_micros: int


class UsageAI(BaseModel):
    """This UTC month. Tokens are what the provider reported; costs are estimates."""

    period_start: datetime
    resets_at: datetime
    requests: int
    failed: int
    input_tokens: int
    output_tokens: int
    without_usage: int  # answered, but the provider did not say what it used
    cost_micros: int  # millionths of `currency`
    cost_unknown: int  # calls whose cost could not be worked out (not in cost_micros)
    currency: str
    cost_basis: Literal["estimated", "confirmed"]
    models: list[UsageModel]


class Usage(BaseModel):
    plan: UsagePlan
    generated_at: datetime
    limits: list[UsageLimit]
    ai: UsageAI


class LimitChange(Input):
    metric: Metric
    period: Period
    limit: Annotated[int, Field(ge=0, le=10**13)] | None = None  # None: no limit
    reason: Reason


class PlanLimitRow(BaseModel):
    metric: str
    period: str
    limit: int | None


class PlanOut(BaseModel):
    id: str
    name: str
    active: bool
    base_plan_id: str | None
    limits: list[PlanLimitRow]


class LimitChangeRecord(BaseModel):
    id: str
    actor_id: str
    scope: Literal["plan", "user"]
    plan_id: str | None
    target_user_id: str | None
    metric: str
    period: str
    action: Literal["set", "clear"]
    before: dict | None
    after: dict | None
    reason: str
    created_at: datetime
