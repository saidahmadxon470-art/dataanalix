from uuid import UUID

from fastapi import APIRouter, Response

from app.dependencies import DbSession, PageParams
from app.file_cleanup import CleansUpFiles
from app.schemas.common import PageOf
from app.schemas.workspace import Workspace, WorkspaceCreate, WorkspaceUpdate
from app.services import workspaces as service

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.post("", response_model=Workspace, status_code=201, operation_id="createWorkspace")
def create_workspace(data: WorkspaceCreate, db: DbSession):
    return service.create(db, data)


@router.get("", response_model=PageOf[Workspace], operation_id="listWorkspaces")
def list_workspaces(db: DbSession, page: PageParams):
    items = service.list_all(db, page.limit, page.offset)
    return {"items": items, "limit": page.limit, "offset": page.offset}


@router.get("/{workspace_id}", response_model=Workspace, operation_id="getWorkspace")
def get_workspace(workspace_id: UUID, db: DbSession):
    return service.get(db, workspace_id)


@router.patch("/{workspace_id}", response_model=Workspace, operation_id="updateWorkspace")
def update_workspace(workspace_id: UUID, data: WorkspaceUpdate, db: DbSession):
    return service.update(db, workspace_id, data)


@router.delete(
    "/{workspace_id}", status_code=204, operation_id="deleteWorkspace", dependencies=[CleansUpFiles]
)
def delete_workspace(workspace_id: UUID, db: DbSession):
    service.delete(db, workspace_id)
    return Response(status_code=204)
