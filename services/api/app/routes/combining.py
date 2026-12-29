from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.combining import service
from app.dependencies import AccessToken, get_database, get_principal
from app.models import Principal
from app.routes.preview import indexed_file
from app.schemas.combining import CombineApply, CombinePreview, CombineRequest, CombineResult
from app.uploads.validation import MB

router = APIRouter(tags=["combining"])
Caller = Annotated[Principal, Depends(get_principal)]


def _files(request: Request, principal: Principal, token: str, body: CombineRequest) -> list:
    """The caller's own files, each with how to read it. 404 when one of them is not theirs."""
    return [indexed_file(request, principal, token, one)[1:] for one in body.datasets]


def _options(body: CombineRequest) -> dict:
    return body.model_dump(exclude={"datasets", "name"})


@router.post(
    "/combinations/preview", response_model=CombinePreview, operation_id="previewCombination"
)
def preview_combination(
    body: CombineRequest, request: Request, principal: Caller, token: AccessToken
):
    """What these files would be as one. Nothing is saved. Ask again while `preparing`."""
    files = _files(request, principal, token, body)
    return service.preview(request.app.state.previews, files, _options(body))


@router.post(
    "/combinations",
    response_model=CombineResult,
    status_code=201,
    operation_id="saveCombination",
)
def save_combination(body: CombineApply, request: Request, principal: Caller, token: AccessToken):
    """Saves it as a new file in the project of the first. The files it is from stay as they are."""
    state = request.app.state
    return service.apply(
        get_database(request),
        principal,
        token,
        state.storage,
        state.previews,
        _files(request, principal, token, body),
        _options(body),
        name=body.name,
        # What the API writes is a CSV file, which may be kept compressed.
        max_bytes=state.settings.max_upload_bytes * 2,
        quota_bytes=state.settings.user_storage_quota_mb * MB,
    )
