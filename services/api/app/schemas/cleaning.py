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
    method: Literal[
        "value", "mean", "median", "frequent", "previous", "same", "typical", "product", "quotient"
    ] = Field(
        description="`frequent`: the most frequent value; `previous`: the one above. By the column"
        " in `of`: `same`, the only value that its name ever has; `typical`, the usual one. From"
        " the two in `of`: `product` and `quotient`"
    )
    value: Annotated[str, StringConstraints(max_length=200)] | None = None
    of: Annotated[list[Position], Field(max_length=2)] = []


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
    steps: list[Step] = Field(
        max_length=20, description="Applied in this order. None: only what is empty is told"
    )


class CleaningApply(CleaningRequest):
    steps: list[Step] = Field(min_length=1, max_length=20, description="Applied in this order")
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


class Gap(BaseModel):
    """The empty cells of one column, after the steps."""

    column: int
    missing: int
    restored: int = Field(description="How many of them `step` fills")
    advised: Literal["drop", "median", "zero", "unknown", "previous"] | None = Field(
        None, description="The usual way of an analyst, when nothing in the file tells the value"
    )
    step: Fill | None = Field(
        description="What the filled rows of the file prove. Null: nothing does, and the cells"
        " stay empty unless the user decides"
    )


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
    gaps: list[Gap] = []


class CleaningPreview(BaseModel):
    status: Literal["ready", "preparing", "failed"]
    error_code: str | None = None
    failed_step: int | None = None
    token: str | None = None
    summary: CleaningSummary | None = None


class CleaningResult(BaseModel):
    dataset: Dataset
    run: AnalysisRun | None
