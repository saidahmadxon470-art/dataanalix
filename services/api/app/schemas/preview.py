from typing import Literal

from pydantic import BaseModel

ColumnType = Literal["text", "integer", "decimal", "date", "datetime", "boolean", "empty"]


class PreviewColumn(BaseModel):
    name: str
    type: ColumnType


class PreviewRow(BaseModel):
    n: int
    values: list[str | None]


class Preview(BaseModel):
    """While `status` is not `ready`, only it and `error_code` are meaningful."""

    status: Literal["ready", "preparing", "failed"]
    error_code: str | None = None
    sheets: list[str] = []
    sheet: int = 0
    columns: list[PreviewColumn] = []
    rows: list[PreviewRow] = []
    total_rows: int = 0
    matched_rows: int = 0
    page: int = 1
    limit: int = 50
