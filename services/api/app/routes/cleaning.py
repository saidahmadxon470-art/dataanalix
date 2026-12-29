from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.cleaning import service
from app.dependencies import AccessToken, get_database, get_principal
from app.models import Principal
from app.routes.preview import indexed_file
from app.schemas.cleaning import CleaningApply, CleaningPreview, CleaningRequest, CleaningResult
from app.schemas.dataset import Dataset
from app.uploads.validation import MB

router = APIRouter(tags=["cleaning"])
Caller = Annotated[Principal, Depends(get_principal)]


def _steps(body: CleaningRequest) -> list[dict]:
    return [step.model_dump() for step in body.steps]


@router.post(
    "/datasets/{dataset_id}/cleaning/preview",
    response_model=CleaningPreview,
    operation_id="previewCleaning",
)
def preview_cleaning(
    dataset_id: UUID,
    body: CleaningRequest,
    request: Request,
    principal: Caller,
    token: AccessToken,
):
    """What the steps would change. Nothing is saved. Ask again while `preparing`."""
    _, dataset, build = indexed_file(request, principal, token, dataset_id)
    return service.preview(request.app.state.previews, build, dataset, body.sheet, _steps(body))


@router.post(
    "/datasets/{dataset_id}/cleaning",
    response_model=CleaningResult,
    status_code=201,
    operation_id="applyCleaning",
)
def apply_cleaning(
    dataset_id: UUID,
    body: CleaningApply,
    request: Request,
    principal: Caller,
    token: AccessToken,
):
    """Saves the previewed result as a new dataset. The source is left as it is."""
    database, dataset, build = indexed_file(request, principal, token, dataset_id)
    state = request.app.state
    return service.apply(
        database,
        principal,
        token,
        state.storage,
        state.previews,
        build,
        dataset,
        sheet=body.sheet,
        steps=_steps(body),
        confirmed=body.token,
        name=body.name,
        # What the API writes is a CSV file, which may be kept compressed.
        max_bytes=state.settings.max_upload_bytes * 2,
        quota_bytes=state.settings.user_storage_quota_mb * MB,
    )


@router.get(
    "/datasets/{dataset_id}/versions",
    response_model=list[Dataset],
    operation_id="listDatasetVersions",
)
def list_versions(dataset_id: UUID, request: Request, principal: Caller):
    """Cleaned datasets made directly from this one, newest first."""
    return service.versions(get_database(request), principal, dataset_id)
