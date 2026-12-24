"""One-time codes for signing in through Telegram (docs/auth.md).

In memory only. A code lives a few minutes and the API runs as one process (docs/deployment.md);
after a restart people ask the bot for a new one. Nothing about a person is written down here.
"""

import hashlib
import secrets
import time
from base64 import urlsafe_b64encode
from dataclasses import dataclass

from app.errors import CodeRejected

CODE_SECONDS = 5 * 60
TICKET_SECONDS = 60
MAX_WRONG = 5


@dataclass(frozen=True)
class Person:
    """Who pressed Start, as Telegram describes them."""

    id: int
    name: str
    username: str | None


@dataclass
class _Code:
    person: Person
    digits: str
    expires: float
    wrong: int = 0


def start_value(secret: str) -> str:
    """What a browser's link carries to the bot. The browser's secret cannot be read from it."""
    return urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()).decode().rstrip("=")


class SignInCodes:
    """Used only on the server's event loop (the bot and async routes), so it needs no lock."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._codes: dict[str, _Code] = {}  # by the start value of the browser that waits
        self._tickets: dict[tuple[str, str], tuple[Person, float]] = {}

    def make(self, start: str, person: Person) -> str:
        """A new code for the browser that shows this link. It replaces an earlier one."""
        self._forget_expired()
        digits = f"{secrets.randbelow(10**6):06}"
        self._codes[start] = _Code(person, digits, self._clock() + CODE_SECONDS)
        return digits

    def check(self, secret: str, digits: str) -> str:
        """The right code from the right browser is exchanged, once, for a grant."""
        start = start_value(secret)
        code = self._codes.get(start)
        if code is None or code.expires <= self._clock():
            raise CodeRejected("code_expired")
        if not secrets.compare_digest(code.digits, digits):
            code.wrong += 1
            if code.wrong < MAX_WRONG:
                raise CodeRejected("code_wrong")
            del self._codes[start]
            raise CodeRejected("code_expired")
        del self._codes[start]
        return self.issue("grant", code.person)

    def issue(self, kind: str, person: Person) -> str:
        """A long random value that stands for this person, for one use within a minute."""
        self._forget_expired()
        ticket = secrets.token_urlsafe(32)
        self._tickets[kind, ticket] = (person, self._clock() + TICKET_SECONDS)
        return ticket

    def redeem(self, kind: str, ticket: str) -> Person | None:
        person, expires = self._tickets.pop((kind, ticket), (None, 0.0))
        return person if expires > self._clock() else None

    def _forget_expired(self) -> None:
        now = self._clock()
        self._codes = {start: code for start, code in self._codes.items() if code.expires > now}
        self._tickets = {key: held for key, held in self._tickets.items() if held[1] > now}
