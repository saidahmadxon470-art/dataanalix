"""The Telegram bot that sends sign-in codes (docs/auth.md).

New messages reach it in one of two ways:
- It asks Telegram for them ("long polling"). This works on a computer without a public address,
  but needs a process that never stops.
- Telegram brings them to the site (a "webhook", TELEGRAM_WEBHOOK_URL). This suits a site whose
  processes run only while somebody visits it.

Telegram gives a bot's messages to one program at a time, and none to those who ask while there is
a webhook: every installation needs a bot of its own, used for nothing else.
"""

import asyncio
import hmac
import logging
import re
from typing import Any

import httpx2

from app.auth.codes import CODE_SECONDS, Person, SignInCodes
from app.ratelimit import RateLimiter

logger = logging.getLogger("dataanalix.telegram")

WAIT_SECONDS = 25  # how long Telegram keeps a question open while there is nothing new
START = re.compile(r"/start (uz|ru|en)-([\w-]{43})", re.ASCII)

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
    "ru": {
        "code": "Код для входа: <code>{code}</code>\n\n"
        "Введите его на странице DATAANALIX. Он действует {minutes} минут.\n\n"
        "Никому не давайте код: он открывает ваш аккаунт. Если вы сами не входите на сайт, "
        "не обращайте внимания на это сообщение.",
        "help": "Этот бот присылает код для входа на сайт DATAANALIX. Чтобы получить код, нажмите "
        "кнопку Telegram на странице входа и вернитесь сюда по ссылке с той страницы.",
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


def _reason(error: Exception) -> str:
    """Never the error itself or its traceback: it can name the address, token included."""
    return str(error) if isinstance(error, TelegramError) else type(error).__name__


class TelegramBot:
    def __init__(
        self, token: str, codes: SignInCodes, base_url: str, webhook_url: str | None = None
    ):
        self.codes = codes
        self.username: str | None = None  # known while messages reach us
        self.webhook_url = webhook_url
        # Telegram shows it with every message it brings, so that nobody else can bring one.
        self.webhook_secret = hmac.new(token.encode(), b"webhook", "sha256").hexdigest()
        self._address = f"{base_url.rstrip('/')}/bot{token}/"
        self._answers = RateLimiter(5)  # to one person per minute
        self._next = 0  # the first message not dealt with yet

    async def run(self) -> None:
        """Asks for messages until it is cancelled. The rest of the site does not depend on it."""
        async with self._client(WAIT_SECONDS + 10) as client:
            failures = 0
            while True:
                try:
                    if self.username is None:
                        name = await self._introduce(client)
                        # Refused if the messages go elsewhere: then no page offers this bot.
                        await self._answer_new(client, wait=0)
                        self.username = name
                        logger.info("Telegram: @%s sends the sign-in codes", name)
                    await self._answer_new(client, WAIT_SECONDS)
                    failures = 0
                except Exception as error:
                    failures += 1
                    if failures == 3:  # one dropped connection is normal and soon forgotten
                        self.username = None
                    pause = min(2**failures, 60)
                    logger.warning("Telegram: %s. Trying again in %s s.", _reason(error), pause)
                    await asyncio.sleep(pause)

    async def ready(self) -> bool:
        """Whether people can get a code now. With a webhook, the first visitor of each process
        makes sure that Telegram knows it."""
        if self.username is None and self.webhook_url:
            try:
                async with self._client(10) as client:
                    self.username = await self._introduce(client)
            except Exception as error:
                logger.warning("Telegram: %s.", _reason(error))
        return self.username is not None

    def answer(self, update: dict[str, Any]) -> dict[str, Any] | None:
        """What to send back for one message, as a call to Telegram; None for nothing."""
        message = update.get("message", {})
        text = self._reply(message)
        if text is None:
            return None
        chat = message["chat"]["id"]
        return {"method": "sendMessage", "chat_id": chat, "text": text, "parse_mode": "HTML"}

    def _client(self, seconds: float) -> httpx2.AsyncClient:
        timeout = httpx2.Timeout(seconds, connect=10)
        return httpx2.AsyncClient(base_url=self._address, timeout=timeout)

    async def _call(self, client: httpx2.AsyncClient, method: str, **parameters: Any) -> Any:
        answer = (await client.post(method, json=parameters)).json()
        if not answer["ok"]:
            raise TelegramError(f"{method}: {answer.get('description')}")
        return answer["result"]

    async def _introduce(self, client: httpx2.AsyncClient) -> str:
        """Returns the bot's username, after telling Telegram where to bring the messages."""
        username = (await self._call(client, "getMe"))["username"]
        if self.webhook_url:
            await self._call(
                client,
                "setWebhook",
                url=self.webhook_url,
                secret_token=self.webhook_secret,
                allowed_updates=["message"],
            )
        return username

    async def _answer_new(self, client: httpx2.AsyncClient, wait: int) -> None:
        updates = await self._call(
            client, "getUpdates", offset=self._next, timeout=wait, allowed_updates=["message"]
        )
        for update in updates:
            # First, so that a message nobody can answer does not hold up the ones after it.
            self._next = update["update_id"] + 1
            # In a thread: a code is written to the database.
            if answer := await asyncio.to_thread(self.answer, update):
                try:
                    await self._call(client, **answer)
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
            language = sender.get("language_code", "")[:2]
            return TEXTS[language if language in TEXTS else "en"]["help"]
        locale, browser = start.groups()
        name = " ".join(filter(None, (sender["first_name"], sender.get("last_name"))))
        code = self.codes.make(browser, Person(sender["id"], name, sender.get("username")))
        return TEXTS[locale]["code"].format(code=code, minutes=CODE_SECONDS // 60)
