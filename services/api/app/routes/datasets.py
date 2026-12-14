from uuid import UUID

from fastapi import APIRouter, Response

from app.dependencies import DbSession, PageParams
from app.file_cleanup import CleansUpFiles
from app.schemas.common import PageOf
from app.schemas.dataset import Dataset, DatasetCreate, DatasetUpdate
from app.services import datasets as service

router = APIRouter(tags=["datasets"])
NESTED = "/projects/{project_id}/datasets"


@router.post(NESTED, response_model=Dataset, status_code=201, operation_id="createDataset")
def create_dataset(project_id: UUID, data: DatasetCreate, db: DbSession):
    return service.create(db, project_id, data)


@router.get(NESTED, response_model=PageOf[Dataset], operation_id="listDatasets")
def list_datasets(project_id: UUID, db: DbSession, page: PageParams):
    items = service.list_in_project(db, project_id, page.limit, page.offset)
    return {"items": items, "limit": page.limit, "offset": page.offset}


@router.get("/datasets", response_model=PageOf[Dataset], operation_id="listAllDatasets")
def list_all_datasets(db: DbSession, page: PageParams):
    """Across every workspace of the signed-in user, newest first."""
    items = service.list_all(db, page.limit, page.offset)
    return {"items": items, "limit": page.limit, "offset": page.offset}


@router.get("/datasets/{dataset_id}", response_model=Dataset, operation_id="getDataset")
def get_dataset(dataset_id: UUID, db: DbSession):
    return service.get(db, dataset_id)


@router.patch("/datasets/{dataset_id}", response_model=Dataset, operation_id="updateDataset")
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
