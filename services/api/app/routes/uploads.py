"""Receives a file as the raw request body, so it is never held in memory as a whole."""

import hashlib
import tempfile
from pathlib import Path
from typing import Annotated
from urllib.parse import quote, unquote
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app.db.database import Database
from app.dependencies import AccessToken, get_database, get_principal
from app.errors import FileRejected, LimitReached, NotFound, ServiceUnavailable
from app.models import Principal
from app.schemas.dataset import Dataset, UploadLimits
from app.services import datasets, projects
from app.uploads import service, validation
from app.uploads.storage import StorageError

router = APIRouter(tags=["uploads"])
Caller = Annotated[Principal, Depends(get_principal)]


@router.get("/uploads/limits", response_model=UploadLimits, operation_id="getUploadLimits")
def upload_limits(request: Request, _: Caller):
    settings = request.app.state.settings
    return {"max_bytes": settings.max_upload_bytes, "formats": list(validation.FORMATS)}


@router.post(
    "/projects/{project_id}/uploads",
    response_model=Dataset,
    status_code=201,
    operation_id="uploadDataset",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/octet-stream": {"schema": {"format": "binary"}}},
        }
    },
)
async def upload_dataset(
    project_id: UUID,
    request: Request,
    principal: Caller,
    token: AccessToken,
    x_file_name: Annotated[str, Header(description="Percent-encoded file name")],
    content_type: Annotated[str, Header()] = "",
    content_length: Annotated[int | None, Header()] = None,
):
    state = request.app.state
    database = get_database(request)
    if state.storage is None:
        raise ServiceUnavailable("File storage is not configured (SUPABASE_PUBLISHABLE_KEY).")

    # Everything that can be refused without reading the file is refused first.
    filename = validation.clean_filename(unquote(x_file_name))
    file_format = validation.format_of(filename, content_type)
    limit = state.settings.max_upload_bytes
    if content_length is not None and content_length > limit:
        raise FileRejected("file_too_large")
    await run_in_threadpool(_require_project, database, principal, project_id)
    if content_length is not None:  # the plan's per-file size, before the file is read
        allowed = await run_in_threadpool(state.meter.limit_of, principal, "file_bytes", "each")
        if allowed is not None and content_length > allowed:
            raise LimitReached("file_bytes", "each", content_length, allowed)

    if not state.upload_slots.acquire(blocking=False):
        raise FileRejected("upload_busy")
    try:
        with tempfile.TemporaryDirectory(prefix="dataanalix-upload-") as folder:
            path = Path(folder) / "file"  # our name, not the sender's
            size, digest = await _receive(request, path, limit)
            await run_in_threadpool(validation.check, path, file_format)
            received = service.Received(path, filename, file_format, size, digest)
            return await run_in_threadpool(
                service.store,
                database,
                principal,
                token,
                state.storage,
                project_id,
                received,
                state.settings.user_storage_quota_mb * validation.MB,
                meter=state.meter,
            )
    except ClientDisconnect:  # cancelled by the sender; the temporary file is gone already
        return Response(status_code=400)
    finally:
        state.upload_slots.release()


@router.get(
    "/datasets/{dataset_id}/file",
    operation_id="downloadDataset",
    response_class=StreamingResponse,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
def download_dataset(dataset_id: UUID, request: Request, principal: Caller, token: AccessToken):
    """The original file, unchanged."""
    with get_database(request).session(principal) as db:
        dataset = datasets.get(db, dataset_id)  # 404 for anyone else's
    if dataset["status"] != "ready" or not dataset["storage_path"]:
        raise NotFound()
    storage = request.app.state.storage
    if storage is None:
        raise ServiceUnavailable("File storage is not configured (SUPABASE_PUBLISHABLE_KEY).")
    try:
        chunks = storage.download(token, dataset["storage_path"])
    except StorageError as exc:
        raise ServiceUnavailable("The file could not be read.") from exc
    name = quote(dataset["original_filename"], safe="")
    return StreamingResponse(
        chunks,
        media_type=validation.FORMATS[dataset["source_format"]][0],
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{name}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _require_project(database: Database, principal: Principal, project_id: UUID) -> None:
    with database.session(principal) as db:
        projects.get(db, project_id)  # 404 for anyone else's


async def _receive(request: Request, path: Path, limit: int) -> tuple[int, str]:
    size, digest = 0, hashlib.sha256()
    with path.open("wb") as file:
        async for chunk in request.stream():
            size += len(chunk)
            if size > limit:  # Content-Length may be missing or untrue
                raise FileRejected("file_too_large")
            digest.update(chunk)
            file.write(chunk)
    return size, digest.hexdigest()
