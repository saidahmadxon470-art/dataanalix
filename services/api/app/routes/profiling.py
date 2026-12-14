from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.dependencies import AccessToken, get_principal
from app.models import Principal
from app.profiling import service
from app.routes.preview import indexed_file
from app.schemas.profiling import DataProfile

router = APIRouter(tags=["profiling"])


@router.get(
    "/datasets/{dataset_id}/profile", response_model=DataProfile, operation_id="profileDataset"
)
def profile_dataset(
    dataset_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_principal)],
    token: AccessToken,
):
    """What the file holds. Computed once; ask again while the answer says `preparing`."""
    database, dataset, build = indexed_file(request, principal, token, dataset_id)
    return service.profile(database, principal, request.app.state.previews, build, dataset)
