"""Keeps the database and the bucket in step.

A file sent by its owner goes straight to Storage. `start` commits a row as `uploading`, which is
what permits one file of that size at that path, and returns the address for it. `finish` checks
what has arrived, and the row becomes `ready`. A cleaned version is sent by the API itself: `store`.
If anything fails the row is deleted. Deleting a row, however it happens, queues its file;
`remove_deleted_files` empties the queue. No database connection is held while a file is in transit.
"""

import logging
import tempfile
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from app.db import crud
from app.db.database import Database, Row
from app.errors import Conflict, FileRejected, NotFound, ServiceUnavailable
from app.models import Principal
from app.services import projects
from app.uploads import packing, validation
from app.uploads.storage import Storage, StorageError
from app.usage.meter import UPLOAD, Meter

logger = logging.getLogger("dataanalix.api")


@dataclass(frozen=True)
class Received:
    path: Path
    filename: str
    format: str
    size: int
    sha256: str


def start(
    database: Database,
    principal: Principal,
    token: str,
    storage: Storage,
    meter: Meter,
    project_id: UUID,
    *,
    filename: str,
    file_format: str,
    size: int,
    quota_bytes: int,
) -> dict:
    """Refuses what can be refused without the file, and says where the file goes."""
    meter.require_room(principal, {"uploads": 1, "upload_bytes": size, "file_bytes": size})
    row = _register(database, principal, project_id, quota_bytes, filename, file_format, size)
    with _all_or_nothing(database, principal, token, storage, row["id"]):
        path = storage.address_for(token, row["storage_path"])
    content_type = validation.FORMATS[file_format][0]
    return {"dataset_id": row["id"], "path": path, "content_type": content_type}


def finish(
    database: Database,
    principal: Principal,
    token: str,
    storage: Storage,
    meter: Meter,
    dataset_id: UUID,
) -> Row:
    """Checks the file that has arrived. It becomes a dataset, or nothing is left of it."""
    with database.session(principal) as db:
        crud.get(db, "datasets", dataset_id)  # 404 for anyone else's
        with db.writer():
            # From here on Storage takes no file for this row: what is checked is what stays.
            row = db.one(
                "update public.datasets set uploaded_at = now()"
                " where id = :id and status = 'uploading' and uploaded_at is null returning *",
                id=dataset_id,
            )
    if row is None:
        raise Conflict("There is no upload to finish here.")

    with _all_or_nothing(database, principal, token, storage, dataset_id):
        with tempfile.TemporaryDirectory(prefix="dataanalix-upload-") as folder:
            path = Path(folder) / "file"  # our name, not the sender's
            sha256 = storage.fetch(token, row["storage_path"], path)
            size = path.stat().st_size
            if size != row["size_bytes"]:  # the database refuses such a file as it arrives
                raise StorageError(f"A file has {size} bytes instead of {row['size_bytes']}")
            if row["source_format"] == "csv":
                packing.unpack(path)
            validation.check(path, row["source_format"])
        # Counted once it is a dataset; a file that was refused does not count.
        details = {"format": row["source_format"]}
        with meter.charge(principal, UPLOAD, quantity=size, metadata=details):
            return _ready(database, principal, dataset_id, sha256)


def cancel(
    database: Database, principal: Principal, token: str, storage: Storage, dataset_id: UUID
) -> None:
    """Forgets an upload that will not be finished. Never a dataset that is ready."""
    with database.session(principal) as db:
        if not _forget(db, dataset_id):
            raise NotFound()
    remove_deleted_files(database, principal, token, storage)


def store(
    database: Database,
    principal: Principal,
    token: str,
    storage: Storage,
    project_id: UUID,
    file: Received,
    quota_bytes: int,
    *,
    name: str,
    **made_from: object,
) -> Row:
    """Saves a file that the API made itself: `made_from` is the `parent_id` of a cleaned version,
    or the files that were `combined_from`."""
    if file.format == "csv" and file.size > packing.PACK_OVER_BYTES:
        path, size, sha256 = packing.pack(file.path)
        file = Received(path, file.filename, file.format, size, sha256)
    row = _register(
        database, principal, project_id, quota_bytes, file.filename, file.format, file.size,
        name=name, **made_from,
    )  # fmt: skip
    with _all_or_nothing(database, principal, token, storage, row["id"]):
        content_type = validation.FORMATS[file.format][0]
        storage.upload(token, row["storage_path"], file.path, content_type)
        return _ready(database, principal, row["id"], file.sha256)


def _register(
    database: Database,
    principal: Principal,
    project_id: UUID,
    quota_bytes: int,
    filename: str,
    file_format: str,
    size: int,
    **more,
) -> Row:
    """The row that permits one file. Its size counts against the owner's quota from now on."""
    with database.session(principal) as db:
        project = projects.get(db, project_id)  # 404 for anyone else's
        with db.writer():
            # Left behind by a browser that was closed or a server that stopped. The address for
            # a file works for two hours.
            db.all(
                "delete from public.datasets where status = 'uploading'"
                " and created_at < now() - interval '3 hours'"
            )
        used = db.one(
            "select coalesce(sum(size_bytes), 0)::bigint as bytes from public.datasets"
            " where storage_path is not null"
        )["bytes"]
        if used + size > quota_bytes:
            raise FileRejected("quota_exceeded")
        with db.writer():
            return crud.insert(
                db,
                "datasets",
                {
                    "workspace_id": project["workspace_id"],
                    "project_id": project_id,
                    "name": Path(filename).stem.strip()[:120] or "dataset",
                    "original_filename": filename,
                    "size_bytes": size,
                    "source_format": file_format,
                    "status": "uploading",
                    # The owner's id comes from the verified token, never from the request.
                    "storage_path": f"{principal.user_id}/{project_id}/{uuid4()}"
                    f"/original.{file_format}",
                }
                | more,
            )


def _ready(database: Database, principal: Principal, dataset_id: UUID, sha256: str) -> Row:
    with database.session(principal) as db, db.writer():
        row = db.one(
            "update public.datasets set status = 'ready', uploaded_at = now(),"
            " content_sha256 = :sha256 where id = :id returning *",
            id=dataset_id,
            sha256=sha256,
        )
    if row is None:  # the dataset or its project was deleted meanwhile
        raise NotFound()
    return row


@contextmanager
def _all_or_nothing(
    database: Database, principal: Principal, token: str, storage: Storage, dataset_id: UUID
):
    """If the work inside fails, neither the row nor its file stays."""
    try:
        yield
    except BaseException as exc:
        try:
            with database.session(principal) as db:
                _forget(db, dataset_id)
        except Exception:
            # It stays `uploading`; the user can delete it, or a later upload will.
            logger.exception("Could not remove an unfinished upload")
        remove_deleted_files(database, principal, token, storage)
        if isinstance(exc, StorageError):
            logger.error("Storage failed during an upload: %s", exc)
            raise ServiceUnavailable("The file could not be stored.") from exc
        raise


def _forget(db, dataset_id: UUID) -> bool:
    """Only an upload that is not finished: a dataset is deleted by its owner."""
    return bool(
        db.all(
            "delete from public.datasets where id = :id and status = 'uploading' returning id",
            id=dataset_id,
        )
    )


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
