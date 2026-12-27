from typing import Literal

from pydantic import BaseModel

ColumnType = Literal["text", "integer", "decimal", "date", "datetime", "boolean", "empty"]


class PreviewColumn(BaseModel):
    name: str
    type: ColumnType


class ReadingNote(BaseModel):
    """Something concluded about how a sheet is written. The page words it by `code`."""

    code: Literal[
        "number",  # the numbers of `column` are written like `written`, which was read as `read`
        "date",  # the same for dates
        "moment",  # the same for dates with a time zone, which are told in Tashkent time
        "unclear",  # `written` can be read in two ways, so the column was left as text
        "not_number",  # a column of numbers is text because of `count` cells like `written`
        "spelling",  # `count` cells like `written` are counted as `read`: one name, two spellings
        "carried",  # `count` empty cells took the date above: it is written once for each day
        "title",  # `count` lines above the table were left out
        "totals",  # `count` rows that only add others up were left out, the first being `row`
        "maybe_total",  # `count` rows were kept, but may be such totals
        "joined",  # this sheet holds the rows of the sheets in `names`
        "multiplied",  # `column` was calculated from the two columns in `names`
        "unfolded",  # `count` columns of days, `written` to `read`, were read one under another
        "taken_as",  # what the numbers under the days are is not written: `column` is a guess
        "repeated",  # `count` rows only repeat others in money, the first being `row`
        "skipped",  # `count` cells like `written` under the days are no numbers
        "sheet",  # only of a report: it is about this sheet, and not about those in `names`
    ]
    sure: bool  # False when the file allows another reading
    column: int | None = None
    written: str | None = None
    read: str | None = None
    count: int | None = None
    row: int | None = None
    agrees: bool | None = None  # whether the file's own totals equal the sums of its rows
    names: list[str] = []


class PreviewRow(BaseModel):
    n: int
    values: list[str | None]


class Preview(BaseModel):
    """While `status` is not `ready`, only it and `error_code` are meaningful."""

    status: Literal["ready", "preparing", "failed"]
    error_code: str | None = None
    sheets: list[str] = []
    sheet: int = 0
    best: int = 0  # the sheet that the desk is made from, unless another is chosen
    columns: list[PreviewColumn] = []
    made: int | None = None  # the column that was calculated and is not in the file
    amount: int | None = None  # the column with the money of sales, when there is one
    notes: list[ReadingNote] = []
    rows: list[PreviewRow] = []
    total_rows: int = 0
    matched_rows: int = 0
    page: int = 1
    limit: int = 50
