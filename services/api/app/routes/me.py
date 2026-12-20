from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from starlette.concurrency import run_in_threadpool

from app.dependencies import AccessToken, DbSession, get_database, get_principal
from app.errors import RateLimited, SettingsRejected
from app.models import Principal
from app.preview.service import file_id
from app.schemas.profile import (
    AccountEvent,
    DeleteAccount,
    Profile,
    ProfileUpdate,
    SecurityEventIn,
)
from app.services import account
from app.services import profiles as service

router = APIRouter(prefix="/me", tags=["profile"])

CurrentUser = Annotated[Principal, Depends(get_principal)]


@router.get("", response_model=Profile, operation_id="getMyProfile")
def get_my_profile(user: CurrentUser, db: DbSession):
    return service.get(db, user)


@router.patch("", response_model=Profile, operation_id="updateMyProfile")
def update_my_profile(data: ProfileUpdate, user: CurrentUser, db: DbSession):
    return service.update(db, user, data)


@router.get("/avatar", operation_id="getMyAvatar", response_class=Response)
def get_my_avatar(request: Request, user: CurrentUser, token: AccessToken, db: DbSession):
    """The picture, for its owner only (the path is built from the caller's id)."""
    present = service.get(db, user)["has_avatar"]
    data, media_type = account.read_avatar(request.app.state.storage, user, token, present)
    return Response(
        data,
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.put("/avatar", status_code=204, operation_id="setMyAvatar")
async def set_my_avatar(request: Request, user: CurrentUser, token: AccessToken):
    """The raw image as the request body: PNG, JPEG or WebP, at most 1 MB."""
    declared = request.headers.get("content-type")
    size = request.headers.get("content-length")
    if size and size.isdigit() and int(size) > account.MAX_AVATAR_BYTES:
        raise SettingsRejected("avatar_too_large")
    data = b""
    async for chunk in request.stream():
        data += chunk
        if len(data) > account.MAX_AVATAR_BYTES:
            raise SettingsRejected("avatar_too_large")
    state = request.app.state
    await run_in_threadpool(
        account.set_avatar, get_database(request), state.storage, user, token, data, declared
    )
    return Response(status_code=204)


@router.delete("/avatar", status_code=204, operation_id="deleteMyAvatar")
def delete_my_avatar(request: Request, user: CurrentUser, token: AccessToken):
    account.remove_avatar(get_database(request), request.app.state.storage, user, token)
    return Response(status_code=204)


@router.get("/events", response_model=list[AccountEvent], operation_id="listMyAccountEvents")
def list_my_events(user: CurrentUser, db: DbSession):
    """Recent security events of this account (row level security shows only the caller's)."""
    return db.all(
        "select event, created_at from public.account_events order by created_at desc limit 20"
    )


@router.post("/events", status_code=204, operation_id="recordMySecurityEvent")
def record_my_event(data: SecurityEventIn, request: Request, user: CurrentUser):
    """For events the web app performs itself with Supabase Auth; only two are accepted."""
    if not request.app.state.event_limiter.allow(user.user_id):
        raise RateLimited()
    account.record(get_database(request), user, data.event)
    return Response(status_code=204)


@router.post("/deletion", status_code=204, operation_id="deleteMyAccount")
def delete_my_account(data: DeleteAccount, request: Request, user: CurrentUser, token: AccessToken):
    """Irreversibly deletes the account and everything it owns (see docs/settings.md)."""
    state = request.app.state
    account.delete_account(
        get_database(request),
        state.storage,
        user,
        token,
        data.confirm_email,
        lambda path: state.previews.discard(file_id(path)),
    )
    return Response(status_code=204)
