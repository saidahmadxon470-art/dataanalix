from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.db.database import Database
from app.dependencies import AccessToken, get_database, get_principal
from app.errors import AppError, NotFound, ServiceUnavailable
from app.models import Principal
from app.preview import service
from app.schemas.preview import Preview
from app.services import datasets

router = APIRouter(tags=["preview"])


class InvalidValue(AppError):
    status_code, code, message = 422, "invalid_value", "The file has no such sheet or column."


def indexed_file(request: Request, principal: Principal, token: str, dataset_id: UUID):
    """The caller's own uploaded dataset, and how to index its file. 404 for anyone else's."""
    database: Database = get_database(request)
    with database.session(principal) as db:
        dataset = datasets.get(db, dataset_id)
    if dataset["status"] != "ready" or not dataset["storage_path"]:
        raise NotFound()
    storage = request.app.state.storage
    if storage is None:
        raise ServiceUnavailable("File storage is not configured (SUPABASE_PUBLISHABLE_KEY).")
    return database, dataset, service.builder(database, principal, token, storage, dataset)


@router.get("/datasets/{dataset_id}/preview", response_model=Preview, operation_id="previewDataset")
def preview_dataset(
    dataset_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_principal)],
    token: AccessToken,
    page: Annotated[int, Query(ge=1, le=10_000_000)] = 1,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    search: Annotated[str, Query(max_length=200)] = "",
    sort: Annotated[int | None, Query(ge=0, le=999, description="Column position")] = None,
    order: Literal["asc", "desc"] = "asc",
    sheet: Annotated[int, Query(ge=0, le=49)] = 0,
):
    """One page of the file. Ask again while the answer says `preparing`."""
    _, dataset, build = indexed_file(request, principal, token, dataset_id)
    try:
        return service.page(
            request.app.state.previews,
            build,
            dataset,
            sheet=sheet,
            number=page,
            limit=limit,
            search=search,
            sort=sort,
            descending=order == "desc",
        )
    except service.InvalidView:
        raise InvalidValue() from None
