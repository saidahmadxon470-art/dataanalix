"""Avatar, account events and account deletion for the signed-in user.

Everything is about the caller: no function takes another user's id. Files are reached with
the user's own token, so storage policies apply as well as these checks.
"""

import logging
from collections.abc import Callable
from datetime import UTC, datetime

from pg8000.exceptions import DatabaseError

from app.db.database import Database
from app.errors import ServiceUnavailable, SettingsRejected, sqlstate
from app.models import Principal
from app.uploads.service import remove_deleted_files
from app.uploads.storage import Storage, StorageError

logger = logging.getLogger("dataanalix.account")

AVATAR_BUCKET = "avatars"
MAX_AVATAR_BYTES = 1024 * 1024
# Typed to delete an account that has no email; the settings page shows the same word.
DELETE_WORD = "DELETE"
# What the file is, from its first bytes. The declared type is never trusted, and SVG (which
# can carry script) is not accepted at all.
_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)


def sniff_image(data: bytes) -> str | None:
    for prefix, media_type in _SIGNATURES:
        if data.startswith(prefix):
            return media_type
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def avatar_path(principal: Principal) -> str:
    return f"{principal.user_id}/avatar"


def _storage(storage: Storage | None) -> Storage:
    if storage is None:
        raise ServiceUnavailable("File storage is not configured.")
    return storage


def record(database: Database, principal: Principal, event: str) -> None:
    with database.session(principal) as db, db.writer():
        db.one("select public.record_account_event(:e)", e=event)


def set_avatar(
    database: Database,
    storage: Storage | None,
    principal: Principal,
    token: str,
    data: bytes,
    declared: str | None,
) -> None:
    if not data:
        raise SettingsRejected("avatar_empty")
    if len(data) > MAX_AVATAR_BYTES:
        raise SettingsRejected("avatar_too_large")
    media_type = sniff_image(data)
    if media_type is None or (declared and declared.split(";")[0].strip() != media_type):
        raise SettingsRejected("avatar_type")
    store, path = _storage(storage), avatar_path(principal)
    try:
        store.remove(token, path, AVATAR_BUCKET)  # replacing: the old one goes first
        store.upload_bytes(token, path, data, media_type, AVATAR_BUCKET)
    except StorageError as exc:
        logger.error("Avatar upload failed: %s", exc)
        raise ServiceUnavailable("The picture could not be stored.") from exc
    with database.session(principal) as db:
        db.one(
            "update public.profiles set avatar_updated_at = :at where id = :id returning id",
            at=datetime.now(UTC),
            id=principal.user_id,
        )
    record(database, principal, "avatar_changed")


def read_avatar(storage: Storage | None, principal: Principal, token: str, present: bool):
    if not present:
        raise SettingsRejected("no_avatar")
    try:
        data = b"".join(_storage(storage).download(token, avatar_path(principal), AVATAR_BUCKET))
    except StorageError as exc:
        raise SettingsRejected("no_avatar") from exc
    return data, sniff_image(data) or "application/octet-stream"


def remove_avatar(
    database: Database, storage: Storage | None, principal: Principal, token: str
) -> None:
    try:
        _storage(storage).remove(token, avatar_path(principal), AVATAR_BUCKET)
    except StorageError as exc:
        raise ServiceUnavailable("The picture could not be removed.") from exc
    with database.session(principal) as db:
        db.one(
            "update public.profiles set avatar_updated_at = null where id = :id returning id",
            id=principal.user_id,
        )
    record(database, principal, "avatar_removed")


def delete_account(
    database: Database,
    storage: Storage | None,
    principal: Principal,
    token: str,
    confirmation: str,
    forget: Callable[[str], None] = lambda path: None,
) -> None:
    """Removes the user's data, then their files, then the account itself.

    The order is the safeguard. Rows go first and queue every stored file; the account is only
    deleted once that queue is empty, so a storage failure stops here with the account still
    there and a retry finishes the job. Nothing is left in storage with no owner to retry it.
    """
    if confirmation.casefold() != (principal.email or DELETE_WORD).casefold():
        raise SettingsRejected("confirm_mismatch")
    store = _storage(storage)
    try:
        store.remove(token, avatar_path(principal), AVATAR_BUCKET)
    except StorageError:
        logger.warning("Avatar could not be removed before deletion; will retry")
    with database.session(principal) as db:
        db.all("delete from public.workspaces where owner_id = :id", id=principal.user_id)
    for _ in range(50):  # 100 files a round
        remove_deleted_files(database, principal, token, store, forget)
        with database.session(principal) as db, db.writer():
            left = db.one("select count(*) as n from public.file_deletions")["n"]
        if not left:
            break
    else:
        raise SettingsRejected("deletion_incomplete")
    if left:
        raise SettingsRejected("deletion_incomplete")
    try:
        with database.session(principal) as db, db.writer():
            db.one("select public.delete_my_account()")
    except DatabaseError as exc:
        if sqlstate(exc) in ("DL002", "DL003"):
            raise SettingsRejected("deletion_incomplete") from exc
        raise
