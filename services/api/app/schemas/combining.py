import datetime as dt
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.cleaning import Position
from app.schemas.common import Input, Name
from app.schemas.dataset import Dataset

MOST_FILES = 12  # a year, a file for each month


class CombineRequest(Input):
    """What to make one file from, and how. What is left out the server decides, and says."""

    datasets: list[UUID] = Field(min_length=2, max_length=MOST_FILES)
    mode: Literal["stack", "lookup"] | None = Field(
        default=None,
        description="stack: rows one under another. lookup: columns of the second file, by a name",
    )
    by_meaning: bool = Field(
        default=True, description="Also take for one column two that mean the same (Summa, Jami)"
    )
    once: bool | None = Field(
        default=None, description="Rows that two files have: leave them in once, or as they are"
    )
    source_column: Annotated[
        str | None, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ] = Field(default=None, description="Name of a column that says which file a row is from")
    order: list[int] | None = Field(
        default=None, max_length=MOST_FILES, description="lookup: [sales, list], positions"
    )
    keys: tuple[Position, Position] | None = Field(
        default=None, description="lookup: the column of each by which rows are found"
    )
    add: list[Position] | None = Field(
        default=None, max_length=1000, description="lookup: columns of the list to add"
    )

    @model_validator(mode="after")
    def _makes_sense(self):
        if len(set(self.datasets)) != len(self.datasets):
            raise ValueError("a file is there twice")
        if self.keys and not self.order:
            raise ValueError("keys need the order of the files")
        return self


class CombineApply(CombineRequest):
    mode: Literal["stack", "lookup"]
    name: Name


class CombinePart(BaseModel):
    name: str
    sheet: str
    rows: int
    first: dt.date | None = None
    last: dt.date | None = None


class CombineColumn(BaseModel):
    name: str
    type: str
    by: Literal["name", "meaning"] = Field(description="Why columns were taken for one")
    mixed: bool = Field(description="Numbers in one file and words in another")
    names: list[str | None] = Field(description="What each file calls it; null: it has none")


class CombineRepeated(BaseModel):
    rows: int = Field(description="Rows that a file before had too")
    likely: bool = Field(description="So many that it must be the same sales twice")
    dropped: int


class CombineFound(BaseModel):
    rows: int
    empty: int
    missing: int
    missing_names: list[str]
    missing_count: int
    unclear_names: list[str]
    unclear_count: int


class CombineFileColumn(BaseModel):
    name: str
    type: str


class CombineSummary(BaseModel):
    mode: Literal["stack", "lookup"]
    parts: list[CombinePart]
    order: list[int]
    files: list[list[CombineFileColumn]] = Field(description="The columns of each file, as sent")
    columns: list[CombineColumn]
    alike: bool = Field(description="False: the files have little in common")
    rows: int
    repeated: CombineRepeated | None = None
    keys: list[int] | None = None
    add: list[int] | None = None
    found: CombineFound | None = None
    names: list[str]
    examples: list[list[str | None]]


class CombinePreview(BaseModel):
    status: Literal["ready", "preparing", "failed"]
    error_code: str | None = None
    summary: CombineSummary | None = None


class CombineResult(BaseModel):
    dataset: Dataset
    summary: CombineSummary
