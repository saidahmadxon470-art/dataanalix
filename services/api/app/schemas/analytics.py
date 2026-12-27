"""What can be asked of the analytics engine, and what it answers.

Each operation is a fixed shape; there is no expression, query or code field anywhere.
"""

from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.common import Input

Position = Annotated[int, Field(ge=0, le=999, description="Column position, from 0")]
Text = Annotated[str, StringConstraints(max_length=500, pattern=r"^[^\x00]*$")]
Period = Literal["day", "week", "month", "quarter", "year"]
Order = Literal["asc", "desc"]


class Filter(Input):
    """All filters must hold. A missing cell matches only `is_missing`."""

    column: Position
    op: Literal[
        "eq",
        "ne",
        "in",
        "contains",
        "gt",
        "gte",
        "lt",
        "lte",
        "between",
        "is_missing",
        "not_missing",
    ]
    value: Text | Annotated[list[Text], Field(max_length=100)] | None = Field(
        default=None,
        description="A list for `in` and `between`; for `contains` a word, or a list: any of them",
    )


class Measure(Input):
    fn: Literal["count", "unique", "sum", "mean", "median", "min", "max", "variance", "std_dev"]
    column: Position | None = Field(default=None, description="Only `count` can do without")


class GroupKey(Input):
    column: Position
    period: Period | None = Field(default=None, description="To group a date column by period")


class _Request(Input):
    sheet: int = Field(default=0, ge=0, le=49)
    filters: list[Filter] = Field(default=[], max_length=10)


class SummaryRequest(_Request):
    operation: Literal["summary"]
    columns: list[Position] = Field(min_length=1, max_length=20)


class DistributionRequest(_Request):
    operation: Literal["distribution"]
    column: Position
    bins: int | None = Field(default=None, ge=2, le=50)


class CorrelationRequest(_Request):
    operation: Literal["correlation"]
    columns: list[Position] = Field(min_length=2, max_length=20)
    method: Literal["pearson", "spearman"] = "pearson"


class CrosstabRequest(_Request):
    operation: Literal["crosstab"]
    rows: Position
    columns: Position


class FrequencyRequest(_Request):
    operation: Literal["frequency"]
    column: Position
    limit: int = Field(default=20, ge=1, le=1000)


GroupKeys = Annotated[list[Position | GroupKey], Field(max_length=3)]


class AggregateRequest(_Request):
    operation: Literal["aggregate"]
    group_by: list[Position | GroupKey] = Field(default=[], max_length=3)
    measures: list[Measure] = Field(min_length=1, max_length=8)
    sort_by: int | None = Field(default=None, ge=0, le=7, description="A position in `measures`")
    order: Order = "desc"
    limit: int = Field(default=100, ge=1, le=1000)


class RatioRequest(_Request):
    operation: Literal["ratio"]
    numerator: Measure
    denominator: Measure
    group_by: Position | GroupKey | GroupKeys | None = Field(
        default=None, description="Of a list, the `key` of a group is a list too"
    )
    order: Order | None = Field(default=None, description="By the ratio; else by the names")
    limit: int = Field(default=100, ge=1, le=1000)


class RankingRequest(_Request):
    operation: Literal["ranking"]
    category: Position
    measure: Measure
    n: int = Field(default=5, ge=1, le=50)


class CompareRequest(_Request):
    operation: Literal["compare"]
    column: Position
    period: Period | None = Field(default=None, description="Set to compare two periods")
    first: Text
    second: Text
    measure: Measure


class RowSort(Input):
    column: Position
    order: Order = "asc"


class RowsRequest(_Request):
    operation: Literal["rows"]
    columns: list[Position] = Field(min_length=1, max_length=50)
    sort: list[RowSort] = Field(default=[], max_length=3)
    limit: int = Field(default=50, ge=1, le=200)


class TrendRequest(_Request):
    operation: Literal["trend"]
    column: Position
    period: Period = "month"
    measure: Measure = Measure(fn="count")


class OutliersRequest(_Request):
    operation: Literal["outliers"]
    column: Position
    method: Literal["iqr", "mad"] = "iqr"
    threshold: float | None = Field(default=None, ge=0.5, le=10)


AnalysisRequest = Annotated[
    SummaryRequest
    | DistributionRequest
    | CorrelationRequest
    | CrosstabRequest
    | FrequencyRequest
    | AggregateRequest
    | RatioRequest
    | RankingRequest
    | CompareRequest
    | RowsRequest
    | TrendRequest
    | OutliersRequest,
    Field(discriminator="operation"),
]


class AnalysisSource(BaseModel):
    dataset_id: UUID
    parent_id: UUID | None = Field(description="The dataset this one was cleaned from")
    content_sha256: str
    sheet: int


class AnalysisColumn(BaseModel):
    index: int
    name: str
    type: str


class AnalysisWarning(BaseModel):
    code: str
    column: int | None
    count: int | None


class AnalysisResponse(BaseModel):
    status: Literal["succeeded", "failed", "preparing"]
    operation: str
    operation_version: str
    parameters: dict[str, Any]
    filters: list[dict[str, Any]]
    source: AnalysisSource
    engine: Literal["pandas", "duckdb"] | None = None
    columns: list[AnalysisColumn] = []
    rows_total: int | None = None
    rows_used: int | None = None
    data: dict[str, Any] | None = Field(default=None, description="Shape depends on `operation`")
    warnings: list[AnalysisWarning] = []
    error_code: str | None = None
    error_column: int | None = None
    duration_ms: int | None = None
    run_id: UUID | None = None
