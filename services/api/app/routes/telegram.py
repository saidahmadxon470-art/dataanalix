"""Signing in with a code from the Telegram bot (docs/auth.md). The only routes without a user.

The web server calls `start` and `code` for a visitor. The others are called from outside, through
the web server: Telegram brings messages to `updates`, and Supabase Auth asks `token` and
`userinfo` who signed in (the two calls of OAuth 2.0). Each of them proves who it is.
"""

import secrets
from itertools import groupby
from typing import Annotated, Any
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBasic, HTTPBasicCredentials
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel

from app.auth.codes import TICKET_SECONDS, fingerprint
from app.auth.telegram import TelegramBot
from app.dependencies import bearer
from app.errors import NotFound, ServiceUnavailable, Unauthorized
from app.schemas.telegram import (
    QrCode,
    TelegramCodeIn,
    TelegramGrant,
    TelegramStart,
    TelegramStartIn,
)

router = APIRouter(prefix="/auth/telegram", tags=["sign-in"])
basic = HTTPBasic(auto_error=False)

CLIENT_ID = "dataanalix"  # the name Supabase Auth gives itself (supabase/config.jsonc)


def get_bot(request: Request) -> TelegramBot:
    if request.app.state.telegram is None:
        raise NotFound("Signing in with Telegram is not set up (TELEGRAM_BOT_TOKEN).")
    return request.app.state.telegram


Bot = Annotated[TelegramBot, Depends(get_bot)]


async def get_ready_bot(bot: Bot) -> TelegramBot:
    if not await bot.ready():
        raise ServiceUnavailable("Telegram does not answer.")
    return bot


async def get_form(request: Request) -> dict[str, list[str]]:
    return parse_qs((await request.body()).decode("ascii", "replace"))


def draw_qr(text: str) -> QrCode:
    code = QRCode(None, QRErrorCorrectLevel.M)
    code.addData(text)
    code.make()
    size = code.getModuleCount()
    path = ""
    for y in range(size):
        for dark, run in groupby(range(size), key=lambda x, y=y: code.isDark(y, x)):
            columns = list(run)
            if dark:
                path += f"M{columns[0]} {y}h{len(columns)}v1h-{len(columns)}z"
    return QrCode(size=size, path=path)


@router.post("/start", response_model=TelegramStart, operation_id="startTelegramSignIn")
def start(data: TelegramStartIn, bot: Annotated[TelegramBot, Depends(get_ready_bot)]):
    """The link one browser shows. Nothing is kept until someone presses Start in the bot."""
    link = f"https://t.me/{bot.username}?start={data.locale}-{fingerprint(data.secret)}"
    return TelegramStart(bot=bot.username, link=link, qr=draw_qr(link))


@router.post("/code", response_model=TelegramGrant, operation_id="checkTelegramCode")
def check_code(data: TelegramCodeIn, bot: Bot):
    return TelegramGrant(grant=bot.codes.check(data.secret, data.code))


@router.post("/updates", include_in_schema=False)
def updates(
    update: dict[str, Any],
    bot: Bot,
    secret: Annotated[str, Header(alias="X-Telegram-Bot-Api-Secret-Token")] = "",
):
    """A message for the bot. Telegram carries out what the answer says."""
    if bot.webhook_url is None:
        raise NotFound("The bot asks for its messages itself (no TELEGRAM_WEBHOOK_URL).")
    if not secrets.compare_digest(secret.encode(), bot.webhook_secret.encode()):
        raise Unauthorized("Unknown sender.")
    return bot.answer(update) or {}


@router.post("/token", include_in_schema=False)
def token(
    request: Request,
    bot: Bot,
    client: Annotated[HTTPBasicCredentials | None, Depends(basic)],
    form: Annotated[dict[str, list[str]], Depends(get_form)],
):
    expected = request.app.state.settings.telegram_login_secret.get_secret_value()
    if (
        client is None
        or client.username != CLIENT_ID
        or not secrets.compare_digest(client.password.encode(), expected.encode())
    ):
        raise Unauthorized("Unknown client.")
    person = bot.codes.redeem("grant", form.get("code", [""])[0])
    if person is None:
        raise Unauthorized("The grant is not valid.")
    return {
        "access_token": bot.codes.issue("access", person),
        "token_type": "Bearer",
        "expires_in": TICKET_SECONDS,
    }


@router.get("/userinfo", include_in_schema=False)
def userinfo(
    bot: Bot, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
):
    person = bot.codes.redeem("access", credentials.credentials) if credentials else None
    if person is None:
        raise Unauthorized()
    # No email: Telegram knows none, and a made-up one would look real.
    return {"sub": str(person.id), "name": person.name, "preferred_username": person.username}
