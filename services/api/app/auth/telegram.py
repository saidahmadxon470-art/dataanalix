"""The Telegram bot that sends sign-in codes (docs/auth.md).

It asks Telegram for new messages ("long polling") instead of being called by it, so it also works
on a computer without a public address. Telegram lets one server at a time ask for a bot's
messages: every installation needs a bot of its own, used for nothing else.
"""

import asyncio
import logging
import re
from typing import Any

import httpx2

from app.auth.codes import CODE_SECONDS, Person, SignInCodes
from app.ratelimit import RateLimiter

logger = logging.getLogger("dataanalix.telegram")

WAIT_SECONDS = 25  # how long Telegram keeps a question open while there is nothing new
START = re.compile(r"/start (uz|en)-([\w-]{43})", re.ASCII)

# In the language of the page the person came from; `help` in the language of their Telegram.
TEXTS = {
    "uz": {
        "code": "Kirish kodingiz: <code>{code}</code>\n\n"
        "Uni DATAANALIX sahifasiga yozing. Kod {minutes} daqiqa ishlaydi.\n\n"
        "Kodni hech kimga bermang: u hisobingizni ochadi. Saytga o'zingiz kirmayotgan "
        "bo'lsangiz, bu xabarga e'tibor bermang.",
        "help": "Bu bot DATAANALIX saytiga kirish kodini yuboradi. Kod olish uchun saytning "
        "kirish sahifasida Telegram tugmasini bosing va o'sha yerdagi havola orqali qayting.",
    },
    "en": {
        "code": "Your sign-in code: <code>{code}</code>\n\n"
        "Type it on the DATAANALIX page. It works for {minutes} minutes.\n\n"
        "Do not give it to anyone: it opens your account. If you are not signing in yourself, "
        "ignore this message.",
        "help": "This bot sends sign-in codes for DATAANALIX. To get one, press the Telegram "
        "button on the login page of the site and come back through the link shown there.",
    },
}


class TelegramError(Exception):
    """What Telegram answered. Unlike the address of a request, it does not hold the token."""


class TelegramBot:
    def __init__(self, token: str, codes: SignInCodes, base_url: str):
        self.codes = codes
        self.username: str | None = None  # known while Telegram answers
        self._address = f"{base_url.rstrip('/')}/bot{token}/"
        self._answers = RateLimiter(5)  # to one person per minute
        self._next = 0  # the first message not dealt with yet

    async def run(self) -> None:
        """Runs until it is cancelled. The rest of the site does not depend on Telegram."""
        timeout = httpx2.Timeout(WAIT_SECONDS + 10, connect=10)
        async with httpx2.AsyncClient(base_url=self._address, timeout=timeout) as client:
            failures = 0
            while True:
                try:
                    if self.username is None:
                        self.username = (await self._call(client, "getMe"))["username"]
                        logger.info("Telegram: @%s sends the sign-in codes", self.username)
                    await self._answer_new(client)
                    failures = 0
                except Exception as error:
                    failures += 1
                    if failures == 3:  # one dropped connection is normal and soon forgotten
                        self.username = None
                    # Never the error or its traceback: it can name the address, token included.
                    reason = error if isinstance(error, TelegramError) else type(error).__name__
                    pause = min(2**failures, 60)
                    logger.warning("Telegram: %s. Trying again in %s s.", reason, pause)
                    await asyncio.sleep(pause)

    async def _call(self, client: httpx2.AsyncClient, method: str, **parameters: Any) -> Any:
        answer = (await client.post(method, json=parameters)).json()
        if not answer["ok"]:
            raise TelegramError(f"{method}: {answer.get('description')}")
        return answer["result"]

    async def _answer_new(self, client: httpx2.AsyncClient) -> None:
        updates = await self._call(
            client,
            "getUpdates",
            offset=self._next,
            timeout=WAIT_SECONDS,
            allowed_updates=["message"],
        )
        for update in updates:
            # First, so that a message nobody can answer does not hold up the ones after it.
            self._next = update["update_id"] + 1
            message = update.get("message", {})
            if text := self._reply(message):
                chat = message["chat"]["id"]
                try:
                    await self._call(
                        client, "sendMessage", chat_id=chat, text=text, parse_mode="HTML"
                    )
                except TelegramError as error:  # they blocked the bot, for example
                    logger.warning("Telegram: %s", error)

    def _reply(self, message: dict[str, Any]) -> str | None:
        sender = message.get("from")
        if not sender or sender["is_bot"] or message["chat"]["type"] != "private":
            return None
        if not self._answers.allow(sender["id"]):
            return None
        start = START.fullmatch(message.get("text", ""))
        if not start:
            uzbek = sender.get("language_code", "").startswith("uz")
            return TEXTS["uz" if uzbek else "en"]["help"]
        locale, browser = start.groups()
        name = " ".join(filter(None, (sender["first_name"], sender.get("last_name"))))
        code = self.codes.make(browser, Person(sender["id"], name, sender.get("username")))
        return TEXTS[locale]["code"].format(code=code, minutes=CODE_SECONDS // 60)
