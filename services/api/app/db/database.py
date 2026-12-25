"""Connection pool. Every query made for a user runs under that user's row level security.

The driver is pg8000 because it is pure Python: Windows Smart App Control can block the
native libraries of compiled drivers.
"""

import json
import ssl
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import UUID

from pg8000.exceptions import InterfaceError
from pg8000.native import Connection

from app.errors import ServiceUnavailable
from app.models import Principal

Row = dict[str, Any]

# How long an unused connection is trusted. A host that sleeps between requests
# (docs/deployment.md) can lose one without noticing: the next query would wait for an answer
# until the timeout below.
IDLE_SECONDS = 60


def connection_arguments(url: str) -> dict[str, Any]:
    """postgresql://user:password@host:port/database[?sslmode=require|verify-full]"""
    parts = urlsplit(url)
    if parts.scheme not in ("postgresql", "postgres") or not parts.hostname or not parts.username:
        raise ValueError("DATABASE_URL must look like postgresql://user:password@host:port/db")

    arguments: dict[str, Any] = {
        "user": unquote(parts.username),
        "password": unquote(parts.password) if parts.password else None,
        "host": parts.hostname,
        "port": parts.port or 5432,
        "database": unquote(parts.path.lstrip("/")) or "postgres",
        "timeout": 20,
    }
    sslmode = parse_qs(parts.query).get("sslmode", ["disable"])[0]
    if sslmode in ("require", "verify-full"):
        context = ssl.create_default_context()
        if sslmode == "require":  # same meaning as libpq: encrypt without verifying
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
        arguments["ssl_context"] = context
    elif sslmode != "disable":
        raise ValueError(f"Unsupported sslmode: {sslmode}")
    return arguments


class Session:
    """The queries a request may run, inside its transaction."""

    def __init__(self, connection: Connection):
        self._connection = connection

    def all(self, query: str, **params: Any) -> list[Row]:
        rows = self._connection.run(query, **params)
        names = [column["name"] for column in self._connection.columns or []]
        return [dict(zip(names, row, strict=True)) for row in rows or []]

    @contextmanager
    def writer(self) -> Iterator[None]:
        """For the statements that record files: the same user, plus system columns."""
        self._connection.run("set local role dataanalix_writer")
        yield
        # Not reached after an error: the whole transaction is rolled back then.
        self._connection.run("set local role authenticated")

    def one(self, query: str, **params: Any) -> Row | None:
        rows = self.all(query, **params)
        return rows[0] if rows else None


class Database:
    def __init__(self, url: str, max_size: int = 10, acquire_timeout: float = 5):
        self._arguments = connection_arguments(url)
        self._slots = threading.BoundedSemaphore(max_size)
        self._idle: list[tuple[Connection, float]] = []  # and since when
        self._lock = threading.Lock()
        self._acquire_timeout = acquire_timeout

    def close(self) -> None:
        with self._lock:
            idle, self._idle = self._idle, []
        for connection, _ in idle:
            _discard(connection)

    def ping(self) -> None:
        with self._transaction("begin") as connection:
            connection.run("select 1")

    @contextmanager
    def session(self, principal: Principal) -> Iterator[Session]:
        """One transaction as `principal`. Commits on success, rolls back on any error."""
        with self._transaction(_begin_as(principal)) as connection:
            yield Session(connection)

    @contextmanager
    def own_session(self) -> Iterator[Session]:
        """One transaction in the name of the API itself, for no user. Its login has rights to
        nothing but the sign-in codes (docs/database.md)."""
        with self._transaction("begin") as connection:
            yield Session(connection)

    @contextmanager
    def _transaction(self, opening: str) -> Iterator[Connection]:
        if not self._slots.acquire(timeout=self._acquire_timeout):
            raise ServiceUnavailable("The database is busy.")
        connection = None
        reusable = False
        try:
            connection = self._begin(opening)
            try:
                yield connection
                connection.run("commit")
                reusable = True
            except BaseException:
                reusable = _rollback(connection)
                raise
        finally:
            if connection is not None:
                if reusable:
                    with self._lock:
                        self._idle.append((connection, time.time()))
                else:
                    _discard(connection)
            self._slots.release()

    def _begin(self, opening: str) -> Connection:
        """Start a transaction, replacing idle connections the server has since closed."""
        while True:
            with self._lock:
                connection, since = self._idle.pop() if self._idle else (None, 0)
            if connection is None:
                connection = Connection(**self._arguments)
                connection.run(opening)
                return connection
            # By the clock on the wall: the other one may stand still while the host sleeps.
            if time.time() - since > IDLE_SECONDS:
                _discard(connection)
                continue
            try:
                connection.run(opening)
                return connection
            except (InterfaceError, OSError):
                _discard(connection)


def _begin_as(principal: Principal) -> str:
    """Opens a transaction as the user, in one round trip to the server.

    Sent as text because a statement with parameters cannot be combined with others. The only
    value in it is the user's id, which is parsed as a UUID first: it cannot hold a quote.
    Both settings are local, so they end with the transaction and nothing leaks to the next one.
    """
    claims = json.dumps({"sub": str(UUID(str(principal.user_id))), "role": "authenticated"})
    return f"begin; set local role authenticated; set local request.jwt.claims = '{claims}'"


def _rollback(connection: Connection) -> bool:
    try:
        connection.run("rollback")
        return True
    except Exception:
        return False


def _discard(connection: Connection) -> None:
    try:
        connection.close()
    except Exception:
        pass  # already broken; nothing left to release
