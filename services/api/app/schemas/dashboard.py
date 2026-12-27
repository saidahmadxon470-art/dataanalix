import datetime as dt
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.common import Input
from app.schemas.preview import ReadingNote

Position = Field(default=None, ge=0, le=999)


class DashboardColumns(Input):
    """Columns the user chose instead of those that were found. `null`: there is no such column."""

    date: int | None = Position
    amount: int | None = Position
    product: int | None = Position
    category: int | None = Position
    location: int | None = Position
    quantity: int | None = Position
    profit: int | None = Position
    cost: int | None = Position
    receipt: int | None = Position
    payment: int | None = Position
    seller: int | None = Position
    customer: int | None = Position


class DashboardFilter(Input):
    """One value that was clicked on. `null` stands for the rows where the cell is empty."""

    column: int = Field(ge=0, le=999)
    value: str | None = Field(default=None, max_length=500)


class DashboardRequest(Input):
    sheet: int | None = Field(default=None, ge=0, le=49)
    columns: DashboardColumns | None = None
    days: int | None = Field(default=None, ge=1, le=3660, description="The last days of the file")
    first: dt.date | None = None
    last: dt.date | None = None
    filters: list[DashboardFilter] = Field(default=[], max_length=6)
    remember: bool | None = Field(
        default=None,
        description="true: keep this sheet and these columns for the file, for its reports and the"
        " assistant too. false: forget what was kept",
    )

    why: bool = Field(default=False, description="Also split the change since the time before")

    @model_validator(mode="after")
    def _one_time(self):
        if self.days and (self.first or self.last):
            raise ValueError("give either days or dates")
        if self.first and self.last and self.first > self.last:
            raise ValueError("first is after last")
        return self


class DashboardDates(BaseModel):
    first: dt.date
    last: dt.date


class DashboardSheet(BaseModel):
    index: int
    name: str


class DashboardColumn(BaseModel):
    index: int
    name: str
    type: str


class DashboardCard(BaseModel):
    """One figure. `before`: the same for as many days before those shown."""

    id: Literal[
        "sales", "profit", "receipts", "rows", "average", "quantity", "day", "mean"
    ]  # fmt: skip
    value: float
    before: float | None = None
    percent: float | None = None
    share: float | None = None  # of the sales, for the profit
    missing: int = Field(0, description="Sales left out of the profit: their cost is not known")
    name: str | None = None  # the column, where the figure is about any column


class DashboardPoint(BaseModel):
    label: str
    value: float
    rows: int | None = None  # not counted where a row is no sale of its own
    partial: bool = Field(description="The file covers only a part of this week or month")


class DashboardRow(BaseModel):
    """One line of a panel. Which fields are filled depends on the panel's kind."""

    label: str | None = None
    weekday: int | None = None  # 1 is Monday
    value: float | None = None
    before: float | None = None
    percent: float | None = None
    share: float | None = None
    rows: int | None = None
    quantity: float | None = None
    profit: float | None = None
    receipts: int | None = None
    days: int | None = None


class DashboardPanel(BaseModel):
    id: str
    kind: Literal["line", "bars", "weekdays", "movers", "asleep"]
    name: str | None = None
    column: int | None = None
    count: int | None = None  # how many there are in all, when only the first are listed
    period: str | None = None
    series: dict[str, list[DashboardPoint]] | None = None
    rows: list[DashboardRow] | None = None
    up: list[DashboardRow] | None = None
    down: list[DashboardRow] | None = None
    late: DashboardDates | None = None  # the time that is looked at, for goods that rose or slept
    early: DashboardDates | None = None  # and the one beside it


class DashboardInsight(BaseModel):
    """What stands out: a code with its numbers. The page puts it into words."""

    code: str
    tone: Literal["good", "bad", "info"]
    facts: dict


class DayNote(Input):
    """What the owner knows of some days and no file tells: repairs, a sale, a new shop near."""

    first: dt.date
    last: dt.date
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

    @model_validator(mode="after")
    def _in_order(self):
        if self.first > self.last:
            raise ValueError("first is after last")
        return self


class DayNotes(Input):
    notes: list[DayNote] = Field(max_length=50)


class WhyPart(BaseModel):
    """A part of the change, in what is added up. The parts of one list add up to all of it."""

    code: Literal["receipts", "rows", "average", "price", "pieces", "new", "gone", "other"]
    effect: float
    value: float | None = None  # how many, or how large one was
    before: float | None = None


class WhyRow(BaseModel):
    label: str | None
    value: float
    before: float
    effect: float
    is_new: bool
    is_gone: bool


class WhyPlace(BaseModel):
    role: str
    name: str
    rows: list[WhyRow]


class WhyEvent(BaseModel):
    """What went on in these days. Not a cause: only the two figures beside each other."""

    code: str
    text: str | None = None  # the owner's own words
    first: dt.date
    last: dt.date
    about: bool = Field(description="By the moon, and not announced yet")
    days: int
    days_before: int
    inside: float | None = Field(description="What a day brought during it, and on other days")
    outside: float | None


class DashboardWhy(BaseModel):
    late: DashboardDates
    early: DashboardDates
    value: float
    before: float
    parts: list[WhyPart]
    kinds: list[WhyPart]
    goods: list[WhyRow]
    places: list[WhyPlace]
    events: list[WhyEvent]
    closed: int = Field(description="Days without a sale, now and in the time before")
    closed_before: int


class DashboardChecks(BaseModel):
    """How many of the questions behind the page the independent verifier agreed with."""

    verified: int
    unverified: int
    failed: int


class Dashboard(BaseModel):
    status: Literal["ready", "preparing", "failed"]
    error_code: str | None = None
    dataset_id: UUID
    complete: bool = Field(default=False, description="False: ask again for what is still missing")
    sheet: int | None = None
    sheets: list[DashboardSheet] = []
    columns: list[DashboardColumn] = []
    roles: DashboardColumns | None = None
    unsure: list[str] = []
    chosen: list[str] = Field(default=[], description="What the user chose, now or before")
    notes: list[ReadingNote] = []  # how the columns that were taken are written
    rows: int | None = None
    # What is added up: the money, the pieces where no money is known, or only the rows counted.
    measure: Literal["money", "pieces", "count"] | None = None
    monthly: bool = Field(default=False, description="One date for each month: no days to tell of")
    span: DashboardDates | None = None
    window: DashboardDates | None = None
    before: DashboardDates | None = None
    stretch: int | None = None
    cards: list[DashboardCard] = []
    panels: list[DashboardPanel] = []
    insights: list[DashboardInsight] = []
    checks: DashboardChecks | None = None
    comparable: bool = Field(default=False, description="There is as much time before to compare")
    why: DashboardWhy | None = None
    day_notes: list[DayNote] = []
