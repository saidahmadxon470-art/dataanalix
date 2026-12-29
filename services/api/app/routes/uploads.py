"""Files: from their owner's browser to Storage and back.

The file itself does not come through here. The API says where it goes, and checks it afterwards.
"""

import asyncio
from threading import BoundedSemaphore
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.dependencies import AccessToken, get_database, get_meter, get_principal
from app.errors import FileRejected, NotFound, ServiceUnavailable
from app.file_cleanup import CleansUpFiles
from app.models import Principal
from app.schemas.dataset import Dataset, UploadLimits, UploadRequest, UploadStart
from app.services import datasets
from app.uploads import packing, service, validation
from app.uploads.storage import Storage, StorageError

router = APIRouter(tags=["uploads"])
Caller = Annotated[Principal, Depends(get_principal)]


def get_storage(request: Request) -> Storage:
    storage = request.app.state.storage
    if storage is None:
        raise ServiceUnavailable("File storage is not configured (SUPABASE_PUBLISHABLE_KEY).")
    return storage


Files = Annotated[Storage, Depends(get_storage)]


@router.get("/uploads/limits", response_model=UploadLimits, operation_id="getUploadLimits")
def upload_limits(request: Request, principal: Caller):
    """The largest file that is taken from this person: what the server bears, or their plan."""
    allowed = [
        item["limit"]
        for item in get_meter(request).overview(principal)["limits"]
        if item["metric"] == "file_bytes" and item["limit"] is not None
    ]
    largest = min(request.app.state.settings.max_upload_bytes, *allowed)
    return {"max_bytes": largest, "formats": list(validation.FORMATS)}


@router.post(
    "/projects/{project_id}/uploads",
    response_model=UploadStart,
    status_code=201,
    operation_id="startUpload",
    dependencies=[CleansUpFiles],
)
def start_upload(
    project_id: UUID,
    data: UploadRequest,
    request: Request,
    principal: Caller,
    token: AccessToken,
    storage: Files,
):
    """Says where to PUT the file. Then ask to finish the upload."""
    settings = request.app.state.settings
    filename = validation.clean_filename(data.filename)
    file_format = validation.format_of(filename, data.content_type)
    if not data.size_bytes:
        raise FileRejected("empty_file")
    if data.size_bytes > settings.max_upload_bytes:
        raise FileRejected("file_too_large")
    return service.start(
        get_database(request),
        principal,
        token,
        storage,
        request.app.state.meter,
        project_id,
        filename=filename,
        file_format=file_format,
        size=data.size_bytes,
        quota_bytes=settings.user_storage_quota_mb * validation.MB,
    )


@router.post("/datasets/{dataset_id}/upload", response_model=Dataset, operation_id="finishUpload")
async def finish_upload(
    dataset_id: UUID, request: Request, principal: Caller, token: AccessToken, storage: Files
):
    """Checks the file that was sent. If it is refused, nothing is left of the upload."""
    state = request.app.state
    await _take(state.upload_slots)
    try:
        return await run_in_threadpool(
            service.finish,
            get_database(request),
            principal,
            token,
            storage,
            state.meter,
            dataset_id,
        )
    finally:
        state.upload_slots.release()


@router.delete("/datasets/{dataset_id}/upload", status_code=204, operation_id="cancelUpload")
def cancel_upload(
    dataset_id: UUID, request: Request, principal: Caller, token: AccessToken, storage: Files
) -> None:
    service.cancel(get_database(request), principal, token, storage, dataset_id)


@router.get(
    "/datasets/{dataset_id}/file",
    operation_id="downloadDataset",
    response_class=StreamingResponse,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
def download_dataset(
    dataset_id: UUID, request: Request, principal: Caller, token: AccessToken, storage: Files
):
    """The original file, unchanged."""
    with get_database(request).session(principal) as db:
        dataset = datasets.get(db, dataset_id)  # 404 for anyone else's
    if dataset["status"] != "ready" or not dataset["storage_path"]:
        raise NotFound()
    try:
        chunks = storage.download(token, dataset["storage_path"])
        if dataset["source_format"] == "csv":
            chunks = packing.unpacked(chunks)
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


async def _take(slots: BoundedSemaphore) -> None:
    """Waits for a turn: the sender has sent the whole file already. No thread waits with it."""
    for _ in range(150):  # half a minute
        if slots.acquire(blocking=False):
            return
        await asyncio.sleep(0.2)
    raise FileRejected("upload_busy")
