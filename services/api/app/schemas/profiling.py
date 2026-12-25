from typing import Literal

from pydantic import BaseModel

from app.schemas.preview import ColumnType

FindingCode = Literal[
    "all_missing",
    "high_missing",
    "constant",
    "mixed_type",
    "invalid_date",
    "mixed_date_formats",
    "outlier",
    "not_finite",
    "placeholder",
    "surrounding_space",
    "inconsistent_spelling",
]


class Example(BaseModel):
    row: int
    value: str


class Finding(BaseModel):
    """A rule some cells matched. Not a verdict that they are wrong."""

    code: FindingCode
    count: int
    percent: float
    examples: list[Example]
    expected: ColumnType | None = None


class ValueCount(BaseModel):
    value: str
    count: int


class NumericStats(BaseModel):
    count: int
    min: str
    max: str
    mean: float | None
    median: float | None
    stddev: float | None


class DateStats(BaseModel):
    formats: list[str]
    min: str
    max: str


class ColumnProfile(BaseModel):
    name: str
    type: ColumnType
    # What a text column was read as to compute statistics, when nearly all of it fits.
    read_as: ColumnType | None
    missing: int
    missing_percent: float
    nulls: int
    empties: int
    blanks: int
    unique: int
    top: list[ValueCount]
    numeric: NumericStats | None
    date: DateStats | None
    excluded: int
    findings: list[Finding]
    unchecked: list[str]
    text_bytes: int


class SheetProfile(BaseModel):
    name: str
    made: int | None  # the column that was calculated and is not in the file
    rows: int
    cells: int
    text_bytes: int
    missing_cells: int
    complete_percent: float | None
    duplicate_rows: int
    duplicate_percent: float
    duplicate_sets: int
    # The column that tells every record from the others, if there is one. Without it, two equal
    # rows may as well be two equal sales.
    key_column: int | None
    duplicate_examples: list[int]
    columns: list[ColumnProfile]


class DataProfile(BaseModel):
    """While `status` is not `ready`, only it and `error_code` are meaningful."""

    status: Literal["ready", "preparing", "failed"]
    error_code: str | None = None
    sheets: list[SheetProfile] = []
