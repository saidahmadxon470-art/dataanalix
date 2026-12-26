"""Shared request and response shapes."""

from typing import Annotated, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Language = Literal["en", "uz", "ru"]  # those of the site: docs/i18n.md says how to add one


class Input(BaseModel):
    """Unknown fields are refused, so a client cannot believe it set owner_id or status."""

    model_config = ConfigDict(extra="forbid")


class Patch(Input):
    """A partial update: send only what changes."""

    not_nullable: ClassVar[tuple[str, ...]] = ("name",)

    @model_validator(mode="after")
    def check_changes(self):
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change")
        for field in self.not_nullable:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class PageOf[T](BaseModel):
    items: list[T]
    limit: int
    offset: int


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[dict[str, str]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class Listing[T](PageOf[T]):
    """A searched, filtered and sorted page, with how many rows match in all."""

    total: int
