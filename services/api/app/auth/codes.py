"""One-time codes for signing in through Telegram (docs/auth.md).

Kept in the database, because the API may run as several processes that share nothing else
(docs/deployment.md). A row lives for minutes, and what it holds opens no account by itself.
"""

import hashlib
import json
import secrets
from base64 import urlsafe_b64encode
from dataclasses import asdict, dataclass

from app.db.database import Database, Session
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


def fingerprint(secret: str) -> str:
    """Stands for a secret where others can see it: in a browser's link and in the database."""
    return urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()).decode().rstrip("=")


class SignInCodes:
    def __init__(self, database: Database):
        self._database = database

    def make(self, start: str, person: Person) -> str:
        """A new code for the browser that shows this link. It replaces an earlier one."""
        digits = f"{secrets.randbelow(10**6):06}"
        with self._database.own_session() as db:
            _forget_expired(db)
            _keep(db, "code", start, person, CODE_SECONDS, digits)
        return digits

    def check(self, secret: str, digits: str) -> str:
        """The right code from the right browser is exchanged, once, for a grant."""
        key = fingerprint(secret)
        with self._database.own_session() as db:
            # Counted before it is compared: attempts made at the same moment take turns here.
            code = db.one(
                "update private.sign_in_codes set attempts = attempts + 1"
                " where kind = 'code' and key = :key and expires_at > now() and attempts < :most"
                " returning digits, attempts, person",
                key=key,
                most=MAX_WRONG,
            )
            if code and secrets.compare_digest(code["digits"], digits):
                db.all("delete from private.sign_in_codes where kind = 'code' and key = :k", k=key)
                return _issue(db, "grant", Person(**code["person"]))
        # Only now: an error inside the transaction would also undo the count.
        again = code and code["attempts"] < MAX_WRONG
        raise CodeRejected("code_wrong" if again else "code_expired")

    def issue(self, kind: str, person: Person) -> str:
        """A long random value that stands for this person, for one use within a minute."""
        with self._database.own_session() as db:
            return _issue(db, kind, person)

    def redeem(self, kind: str, ticket: str) -> Person | None:
        with self._database.own_session() as db:
            row = db.one(
                "delete from private.sign_in_codes"
                " where kind = :kind and key = :key and expires_at > now() returning person",
                kind=kind,
                key=fingerprint(ticket),
            )
        return Person(**row["person"]) if row else None

    def forget_expired(self) -> None:
        """Making a code does this too; this is for days without a sign-in."""
        with self._database.own_session() as db:
            _forget_expired(db)


def _forget_expired(db: Session) -> None:
    db.all("delete from private.sign_in_codes where expires_at <= now()")


def _issue(db: Session, kind: str, person: Person) -> str:
    ticket = secrets.token_urlsafe(32)
    _keep(db, kind, fingerprint(ticket), person, TICKET_SECONDS)
    return ticket


def _keep(
    db: Session, kind: str, key: str, person: Person, seconds: int, digits: str | None = None
) -> None:
    db.all(
        "insert into private.sign_in_codes (kind, key, person, digits, expires_at)"
        " values (:kind, :key, cast(:person as jsonb), :digits,"
        " now() + :seconds * interval '1 second')"
        " on conflict (kind, key) do update set person = excluded.person,"
        " digits = excluded.digits, attempts = 0, expires_at = excluded.expires_at",
        kind=kind,
        key=key,
        person=json.dumps(asdict(person)),
        digits=digits,
        seconds=seconds,
    )
