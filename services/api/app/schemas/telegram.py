from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.schemas.common import Input

# Random, made by the web server for one browser (32 bytes as base64url).
BrowserSecret = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{43}$")]


class TelegramStartIn(Input):
    secret: BrowserSecret
    locale: Literal["uz", "en"]


class QrCode(BaseModel):
    """`path` draws the dark squares in an SVG of `size` by `size`, without a margin."""

    size: int
    path: str


class TelegramStart(BaseModel):
    bot: str
    link: str
    qr: QrCode


class TelegramCodeIn(Input):
    secret: BrowserSecret
    code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class TelegramGrant(BaseModel):
    """For Supabase Auth only, once, within a minute."""

    grant: str
