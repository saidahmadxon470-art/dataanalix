"""Reports: the request to make one, the list of them, and one with its content."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.common import Input
from app.schemas.preview import ReadingNote

Language = Literal["en", "uz", "ru"]
Kind = Literal["sales", "runs"]
Role = Literal["date", "amount", "product", "category", "location", "quantity"]
Status = Literal["verified", "partially_verified", "unverified", "failed"]
Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00]*$"),
]
Position = Annotated[int, Field(ge=0, le=999)]


class SalesColumns(Input):
    """Positions in the sheet, from 0. Left out, a column is found from its name and type."""

    date: Position | None = None
    amount: Position | None = None
    product: Position | None = None
    category: Position | None = None
    location: Position | None = None
    quantity: Position | None = None


class ReportCreate(Input):
    kind: Kind = "sales"
    language: Language = "en"
    title: Title | None = None
    # Left out, the likeliest sheet of the file is taken.
    sheet: int | None = Field(default=None, ge=0, le=49)
    # kind "sales": the shop's sales questions are asked of the file.
    columns: SalesColumns | None = None
    # kind "sales": only the sales of these days. Left out, those of the whole file.
    first: date | None = None
    last: date | None = None
    # kind "runs": finished calculations of this dataset, from its history.
    run_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=12)
    # The user looked at how the file was read, and it is right: what was only the likeliest
    # reading then no longer keeps the report from being verified.
    confirmed: bool = False
    # An AI-written summary is an opt-in: it sends results (labels and numbers) to the provider.
    include_ai: bool = False
    # Columns that look like personal data (e-mail, phone, card) are refused unless confirmed.
    allow_sensitive: bool = False

    @model_validator(mode="after")
    def check_kind(self):
        if self.kind == "runs" and not self.run_ids:
            raise ValueError("run_ids is required for a report of calculations")
        if self.kind == "sales" and self.run_ids:
            raise ValueError("run_ids is only for a report of calculations")
        if (self.first is None) != (self.last is None):
            raise ValueError("give both the first and the last day")
        if self.first and self.last and self.first > self.last:
            raise ValueError("first is after last")
        if self.first and self.kind != "sales":
            raise ValueError("days are only for a sales report")
        return self


class ReportColumn(BaseModel):
    index: int
    name: str
    type: str


class ReportSheet(BaseModel):
    index: int
    name: str


class ReportDays(BaseModel):
    first: date
    last: date


class SalesColumnsGuess(BaseModel):
    """What a sales report would use, to show before it is made."""

    status: Literal["ready", "preparing"]
    sheet: int = 0
    sheets: list[ReportSheet] = []  # those with rows
    columns: list[ReportColumn] = []
    detected: SalesColumns | None = None
    days: ReportDays | None = None  # those the file has, by the date column found
    amount_is_price: bool = False
    unsure: list[Role] = []  # the columns that are only the likeliest ones for their role
    notes: list[ReadingNote] = []  # how the sheet and the columns found were read


class ReportListItem(BaseModel):
    id: UUID
    dataset_id: UUID
    dataset_name: str
    project_id: UUID
    project_name: str
    kind: Kind
    title: str
    language: Language
    status: Literal["generating", "ready", "failed"]
    verification_status: Status | None
    ai_state: Literal["off", "unavailable", "withheld", "written"]
    pdf_bytes: int | None
    xlsx_bytes: int | None
    created_at: datetime


class Report(ReportListItem):
    """`content` is the report as stored: sections, findings, texts and verification statuses."""

    content: dict[str, Any] | None
    generator_version: str | None
    outline: dict[str, Any] | None = None
