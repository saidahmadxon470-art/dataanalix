from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.analysis import AnalysisRun
from app.schemas.common import Input, Name
from app.schemas.dataset import Dataset
from app.schemas.preview import ColumnType

Position = Annotated[int, Field(ge=0, le=999, description="Column position, from 0")]
Positions = Annotated[list[Position], Field(max_length=1000)]
Chosen = Annotated[list[Position], Field(min_length=1, max_length=1000)]


class Trim(Input):
    op: Literal["trim"]
    columns: Positions = Field(default=[], description="Empty means every column")
    collapse_spaces: bool = False


class Case(Input):
    op: Literal["case"]
    columns: Chosen
    mode: Literal["lower", "upper", "title"]


class BlankPlaceholders(Input):
    op: Literal["blank_placeholders"]
    columns: Positions = Field(default=[], description="Empty means every column")


class Convert(Input):
    op: Literal["convert"]
    column: Position
    to: Literal["integer", "decimal", "date", "boolean"]
    invalid: Literal["keep", "empty", "drop"] = Field(
        description="What happens to a value that cannot be read as the target type"
    )


class Fill(Input):
    op: Literal["fill"]
    column: Position
    method: Literal["mean", "median", "value"]
    value: Annotated[str, StringConstraints(max_length=200)] | None = None


class DropMissing(Input):
    op: Literal["drop_missing"]
    columns: Chosen


class DropDuplicates(Input):
    op: Literal["drop_duplicates"]


Step = Annotated[
    Trim | Case | BlankPlaceholders | Convert | Fill | DropMissing | DropDuplicates,
    Field(discriminator="op"),
]


class CleaningRequest(Input):
    sheet: int = Field(default=0, ge=0, le=49)
    steps: list[Step] = Field(min_length=1, max_length=20, description="Applied in this order")


class CleaningApply(CleaningRequest):
    token: str = Field(min_length=64, max_length=64, description="From the preview being confirmed")
    name: Name


class StepOutcome(BaseModel):
    op: str
    cells_changed: int
    rows_removed: int


class ColumnChange(BaseModel):
    index: int
    name: str
    changed: int
    type_before: ColumnType
    type_after: ColumnType
    missing_before: int
    missing_after: int


class ChangedCell(BaseModel):
    row: int
    column: int
    before: str | None
    after: str | None


class RemovedRow(BaseModel):
    row: int
    values: list[str | None]


class CleaningSummary(BaseModel):
    rows_before: int
    rows_after: int
    rows_removed: int
    rows_changed: int
    cells_changed: int
    steps: list[StepOutcome]
    columns: list[ColumnChange]
    changed_examples: list[ChangedCell]
    removed_examples: list[RemovedRow]
    formula_cells: int = Field(description="Saved text a spreadsheet might run as a formula")
    warnings: list[str]


class CleaningPreview(BaseModel):
    status: Literal["ready", "preparing", "failed"]
    error_code: str | None = None
    failed_step: int | None = None
    token: str | None = None
    summary: CleaningSummary | None = None


class CleaningResult(BaseModel):
    dataset: Dataset
    run: AnalysisRun | None
