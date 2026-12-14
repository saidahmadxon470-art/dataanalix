from uuid import UUID

from fastapi import APIRouter, Response

from app.dependencies import DbSession, PageParams
from app.file_cleanup import CleansUpFiles
from app.schemas.common import PageOf
from app.schemas.project import Project, ProjectCreate, ProjectUpdate
from app.services import projects as service

router = APIRouter(tags=["projects"])
NESTED = "/workspaces/{workspace_id}/projects"


@router.post(NESTED, response_model=Project, status_code=201, operation_id="createProject")
def create_project(workspace_id: UUID, data: ProjectCreate, db: DbSession):
    return service.create(db, workspace_id, data)


@router.get(NESTED, response_model=PageOf[Project], operation_id="listProjects")
def list_projects(workspace_id: UUID, db: DbSession, page: PageParams):
    items = service.list_in_workspace(db, workspace_id, page.limit, page.offset)
    return {"items": items, "limit": page.limit, "offset": page.offset}


@router.get("/projects", response_model=PageOf[Project], operation_id="listAllProjects")
def list_all_projects(db: DbSession, page: PageParams):
    """Across every workspace of the signed-in user, newest first."""
    items = service.list_all(db, page.limit, page.offset)
    return {"items": items, "limit": page.limit, "offset": page.offset}


@router.get("/projects/{project_id}", response_model=Project, operation_id="getProject")
def get_project(project_id: UUID, db: DbSession):
    return service.get(db, project_id)


@router.patch("/projects/{project_id}", response_model=Project, operation_id="updateProject")
def update_project(project_id: UUID, data: ProjectUpdate, db: DbSession):
    return service.update(db, project_id, data)


@router.delete(
    "/projects/{project_id}",
    status_code=204,
    operation_id="deleteProject",
    dependencies=[CleansUpFiles],
)
def delete_project(project_id: UUID, db: DbSession):
    service.delete(db, project_id)
    return Response(status_code=204)
