"""Small regular work that no visitor starts. A scheduler calls it (docs/deployment.md)."""

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials

from app.auth.codes import SignInCodes
from app.dependencies import bearer, get_database
from app.errors import NotFound, Unauthorized

router = APIRouter(tags=["system"])


@router.post("/upkeep", include_in_schema=False)
def upkeep(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> dict[str, str]:
    """Forgets sign-in codes nobody used. The query itself is of use too: Supabase pauses a free
    project whose database is quiet for a week."""
    expected = request.app.state.settings.cron_secret
    if expected is None:
        raise NotFound("No scheduler is expected (CRON_SECRET).")
    given = credentials.credentials if credentials else ""
    if not secrets.compare_digest(given.encode(), expected.get_secret_value().encode()):
        raise Unauthorized("Unknown caller.")
    SignInCodes(get_database(request)).forget_expired()
    return {"status": "done"}
