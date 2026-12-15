from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.dependencies import DbSession, PageParams
from app.file_cleanup import CleansUpFiles
from app.schemas.common import Listing
from app.schemas.dataset import (
    DatasetCreate,
    DatasetImpact,
    DatasetListItem,
    DatasetUpdate,
)
from app.services import datasets as service

router = APIRouter(tags=["datasets"])
NESTED = "/projects/{project_id}/datasets"

Search = Annotated[str | None, Query(max_length=100, description="Words in the name or file name")]


def _page(db, page, **filters):
    items, total = service.search(db, limit=page.limit, offset=page.offset, **filters)
    return {"items": items, "limit": page.limit, "offset": page.offset, "total": total}


@router.post(NESTED, response_model=DatasetListItem, status_code=201, operation_id="createDataset")
def create_dataset(project_id: UUID, data: DatasetCreate, db: DbSession):
    return service.create(db, project_id, data)


@router.get(NESTED, response_model=Listing[DatasetListItem], operation_id="listDatasets")
def list_datasets(
    project_id: UUID,
    db: DbSession,
    page: PageParams,
    q: Search = None,
    status: service.Status | None = None,
    kind: service.Kind | None = None,
    sort: service.Sort = "created",
    desc: bool = True,
):
    return _page(
        db, page, project_id=project_id, q=q, status=status, kind=kind, sort=sort, descending=desc
    )


@router.get("/datasets", response_model=Listing[DatasetListItem], operation_id="listAllDatasets")
def list_all_datasets(
    db: DbSession,
    page: PageParams,
    q: Search = None,
    status: service.Status | None = None,
    kind: service.Kind | None = None,
    sort: service.Sort = "created",
    desc: bool = True,
):
    """Across every workspace of the signed-in user. `kind` tells originals from cleaned copies."""
    return _page(db, page, q=q, status=status, kind=kind, sort=sort, descending=desc)


@router.get("/datasets/{dataset_id}", response_model=DatasetListItem, operation_id="getDataset")
def get_dataset(dataset_id: UUID, db: DbSession):
    return service.get_listed(db, dataset_id)


@router.get(
    "/datasets/{dataset_id}/impact", response_model=DatasetImpact, operation_id="getDatasetImpact"
)
def get_dataset_impact(dataset_id: UUID, db: DbSession):
    """What deleting the dataset would remove with it, to show before asking to confirm."""
    return service.impact(db, dataset_id)


@router.patch(
    "/datasets/{dataset_id}", response_model=DatasetListItem, operation_id="updateDataset"
)
def update_dataset(dataset_id: UUID, data: DatasetUpdate, db: DbSession):
    return service.update(db, dataset_id, data)


@router.delete(
    "/datasets/{dataset_id}",
    status_code=204,
    operation_id="deleteDataset",
    dependencies=[CleansUpFiles],
)
def delete_dataset(dataset_id: UUID, db: DbSession):
    service.delete(db, dataset_id)
    return Response(status_code=204)
