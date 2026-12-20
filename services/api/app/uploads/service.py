"""Keeps the database and the bucket in step.

Upload: the row is committed as `uploading` (which is what permits writing that one path),
the file is sent, then the row becomes `ready`. If anything fails the row is deleted.
Deleting a row, however it happens, queues its file; `remove_deleted_files` empties the queue.
No database connection is held while a file is in transit.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from app.db import crud
from app.db.database import Database, Row
from app.errors import FileRejected, NotFound, ServiceUnavailable
from app.models import Principal
from app.services import projects
from app.uploads.storage import Storage, StorageError
from app.uploads.validation import FORMATS
from app.usage.meter import UPLOAD, Meter

logger = logging.getLogger("dataanalix.api")


@dataclass(frozen=True)
class Received:
    path: Path
    filename: str
    format: str
    size: int
    sha256: str


def store(
    database: Database,
    principal: Principal,
    token: str,
    storage: Storage,
    project_id: UUID,
    file: Received,
    quota_bytes: int,
    *,
    name: str | None = None,
    parent_id: UUID | None = None,
    meter: Meter | None = None,
) -> Row:
    """Saves a file as a dataset. With a meter, it counts as one upload of `file.size` bytes."""
    if meter is None:
        return _store(database, principal, token, storage, project_id, file, quota_bytes,
                      name, parent_id)  # fmt: skip
    # Counted once it is finished; released if it was refused or failed on the way.
    with meter.charge(principal, UPLOAD, quantity=file.size, metadata={"format": file.format}):
        return _store(database, principal, token, storage, project_id, file, quota_bytes,
                      name, parent_id)  # fmt: skip


def _store(database, principal, token, storage, project_id, file, quota_bytes, name, parent_id):
    # The owner's id comes from the verified token, never from the request.
    storage_path = f"{principal.user_id}/{project_id}/{uuid4()}/original.{file.format}"

    with database.session(principal) as db:
        project = projects.get(db, project_id)
        with db.writer():
            # Left behind if the server stopped in the middle of an upload.
            db.all(
                "delete from public.datasets where status = 'uploading'"
                " and created_at < now() - interval '1 hour'"
            )
        used = db.one(
            "select coalesce(sum(size_bytes), 0)::bigint as bytes from public.datasets"
            " where storage_path is not null"
        )["bytes"]
        if used + file.size > quota_bytes:
            raise FileRejected("quota_exceeded")
        with db.writer():
            row = crud.insert(
                db,
                "datasets",
                {
                    "workspace_id": project["workspace_id"],
                    "project_id": project_id,
                    "name": name or Path(file.filename).stem.strip()[:120] or "dataset",
                    "original_filename": file.filename,
                    "size_bytes": file.size,
                    "source_format": file.format,
                    "status": "uploading",
                    "storage_path": storage_path,
                    "content_sha256": file.sha256,
                    **({"parent_id": parent_id} if parent_id else {}),
                },
            )

    try:
        storage.upload(token, storage_path, file.path, FORMATS[file.format][0])
        with database.session(principal) as db, db.writer():
            ready = db.one(
                "update public.datasets set status = 'ready', uploaded_at = now()"
                " where id = :id returning *",
                id=row["id"],
            )
        if ready is None:  # the dataset or its project was deleted meanwhile
            raise NotFound()
        return ready
    except BaseException as exc:
        _discard(database, principal, row["id"])
        remove_deleted_files(database, principal, token, storage)
        if isinstance(exc, StorageError):
            logger.error("Upload to storage failed: %s", exc)
            raise ServiceUnavailable("The file could not be stored.") from exc
        raise


def _discard(database: Database, principal: Principal, dataset_id: UUID) -> None:
    try:
        with database.session(principal) as db:
            db.all("delete from public.datasets where id = :id", id=dataset_id)
    except Exception:
        # It stays `uploading`; the user can delete it, or a later upload will.
        logger.exception("Could not remove an unfinished upload")


def remove_deleted_files(
    database: Database,
    principal: Principal,
    token: str,
    storage: Storage,
    forget: Callable[[str], None] = lambda storage_path: None,
) -> None:
    """Never raises: whatever cannot be removed now stays queued for the next time."""
    try:
        with database.session(principal) as db, db.writer():
            queued = db.all("select storage_path, bucket from public.file_deletions limit 100")
        for item in queued:
            if item["bucket"] == "datasets":
                forget(item["storage_path"])  # its preview, even if storage is down
            storage.remove(token, item["storage_path"], item["bucket"])
            with database.session(principal) as db, db.writer():
                db.all(
                    "delete from public.file_deletions where storage_path = :path",
                    path=item["storage_path"],
                )
    except Exception:
        logger.exception("Could not remove deleted files; they stay queued")
