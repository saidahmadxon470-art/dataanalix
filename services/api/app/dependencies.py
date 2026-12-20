"""FastAPI dependencies that routes share."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.database import Database, Session
from app.errors import RateLimited, ServiceUnavailable, Unauthorized
from app.models import Principal

bearer = HTTPBearer(auto_error=False, description="Supabase Auth access token")


def get_principal(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Principal:
    if credentials is None:
        raise Unauthorized()
    if request.app.state.token_verifier is None:
        raise ServiceUnavailable("Authentication is not configured (SUPABASE_URL).")
    principal = request.app.state.token_verifier.verify(credentials.credentials)
    if not request.app.state.request_limiter.allow(principal.user_id):
        raise RateLimited()
    return principal


def get_access_token(
    _: Annotated[Principal, Depends(get_principal)],  # verified before it is passed on
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    return credentials.credentials


AccessToken = Annotated[str, Depends(get_access_token)]


def get_database(request: Request) -> Database:
    if request.app.state.database is None:
        raise ServiceUnavailable("The database is not configured (DATABASE_URL).")
    return request.app.state.database


def get_session(
    request: Request,
    principal: Annotated[Principal, Depends(get_principal)],
) -> Iterator[Session]:
    # Authentication is resolved first, so anonymous callers learn nothing about configuration.
    with get_database(request).session(principal) as session:
        yield session


# scope="function": commit before the response is sent, so a failed commit is reported
# and a client can read what it just wrote.
DbSession = Annotated[Session, Depends(get_session, scope="function")]


class Page:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    ):
        self.limit = limit
        self.offset = offset


PageParams = Annotated[Page, Depends()]


Caller = Annotated[Principal, Depends(get_principal)]


def get_meter(request: Request):
    if request.app.state.meter is None:
        raise ServiceUnavailable("The database is not configured (DATABASE_URL).")
    return request.app.state.meter
