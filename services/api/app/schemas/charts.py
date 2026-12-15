"""What a chart is: a typed description of which calculation to draw and how to label it.

It holds no values. The numbers are calculated from the dataset each time it is drawn.
"""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.analytics import (
    AnalysisColumn,
    AnalysisSource,
    AnalysisWarning,
    Filter,
    Measure,
    Period,
    Position,
)
from app.schemas.common import Input, Name

Title = Annotated[str, StringConstraints(max_length=120, pattern=r"^[^\x00]*$")]
Label = Annotated[str, StringConstraints(max_length=80, pattern=r"^[^\x00]*$")]


class _Chart(Input):
    sheet: int = Field(default=0, ge=0, le=49)
    filters: list[Filter] = Field(default=[], max_length=10)
    title: Title = ""
    x_label: Label = ""
    y_label: Label = ""
    legend: bool = True
    data_labels: bool = False


class CategoryChart(_Chart):
    """One measure over categories, dates or numbers."""

    type: Literal["bar", "hbar", "line", "area", "stacked"]
    x: Position
    period: Period | None = Field(default=None, description="For a date axis; month if unset")
    y: Measure = Measure(fn="count")
    split: Position | None = Field(default=None, description="A series per value of this column")
    order: Literal["value", "category"] = Field(
        default="value", description="Bars only; lines and dates always run in order"
    )
    limit: int = Field(default=20, ge=2, le=50, description="How many categories of a bar chart")


class ShareChart(_Chart):
    """Parts of a whole: only counts and sums of values that are not negative."""

    type: Literal["pie", "donut"]
    x: Position
    period: Period | None = None
    y: Measure = Measure(fn="count")
    limit: int = Field(default=6, ge=2, le=7, description="The rest are added into one slice")


class ScatterChart(_Chart):
    type: Literal["scatter"]
    x: Position
    y: Position
    split: Position | None = None


class HistogramChart(_Chart):
    type: Literal["histogram"]
    x: Position
    bins: int | None = Field(default=None, ge=2, le=50)


class BoxChart(_Chart):
    type: Literal["box"]
    y: Position
    x: Position | None = Field(default=None, description="A box per category of this column")


class HeatmapChart(_Chart):
    """Correlation between number columns."""

    type: Literal["heatmap"]
    columns: list[Position] = Field(min_length=2, max_length=12)
    method: Literal["pearson", "spearman"] = "pearson"


ChartConfig = Annotated[
    CategoryChart | ShareChart | ScatterChart | HistogramChart | BoxChart | HeatmapChart,
    Field(discriminator="type"),
]


class ChartRequest(Input):
    config: ChartConfig


class ChartCreate(Input):
    name: Name
    config: ChartConfig


class ChartUpdate(Input):
    name: Name | None = None
    config: ChartConfig | None = None


class Chart(BaseModel):
    id: UUID
    workspace_id: UUID
    dataset_id: UUID
    name: str
    config: ChartConfig
    created_at: datetime
    updated_at: datetime


class ChartData(BaseModel):
    """The calculated values of a chart, or why there are none."""

    status: Literal["succeeded", "failed", "preparing"]
    source: AnalysisSource
    engine: Literal["pandas", "duckdb"] | None = None
    columns: list[AnalysisColumn] = []
    rows_total: int | None = None
    rows_used: int | None = None
    data: dict[str, Any] | None = Field(default=None, description="Shape depends on the chart type")
    warnings: list[AnalysisWarning] = []
    error_code: str | None = None
    error_column: int | None = None
    duration_ms: int | None = None


class ChartListItem(Chart):
    """A saved chart with its source."""

    dataset_name: str
    dataset_status: str
    project_id: UUID
    project_name: str
