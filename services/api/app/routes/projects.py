from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.dependencies import DbSession, PageParams
from app.file_cleanup import CleansUpFiles
from app.schemas.common import Listing
from app.schemas.project import ProjectCreate, ProjectSummary, ProjectUpdate
from app.services import projects as service

router = APIRouter(tags=["projects"])
NESTED = "/workspaces/{workspace_id}/projects"

Search = Annotated[
    str | None, Query(max_length=100, description="Words in the name or description")
]
Sort = Annotated[service.Sort, Query(description="What to sort by")]
Descending = Annotated[bool, Query(description="Newest, last or largest first")]


def _page(db, page, **filters):
    items, total = service.search(db, limit=page.limit, offset=page.offset, **filters)
    return {"items": items, "limit": page.limit, "offset": page.offset, "total": total}


@router.post(NESTED, response_model=ProjectSummary, status_code=201, operation_id="createProject")
def create_project(workspace_id: UUID, data: ProjectCreate, db: DbSession):
    return service.create(db, workspace_id, data)


@router.get(NESTED, response_model=Listing[ProjectSummary], operation_id="listProjects")
def list_projects(
    workspace_id: UUID,
    db: DbSession,
    page: PageParams,
    q: Search = None,
    sort: Sort = "activity",
    desc: Descending = True,
):
    return _page(db, page, workspace_id=workspace_id, q=q, sort=sort, descending=desc)


@router.get("/projects", response_model=Listing[ProjectSummary], operation_id="listAllProjects")
def list_all_projects(
    db: DbSession,
    page: PageParams,
    q: Search = None,
    sort: Sort = "activity",
    desc: Descending = True,
):
    """Across every workspace of the signed-in user. Latest activity first by default."""
    return _page(db, page, q=q, sort=sort, descending=desc)


@router.get("/projects/{project_id}", response_model=ProjectSummary, operation_id="getProject")
def get_project(project_id: UUID, db: DbSession):
    return service.get(db, project_id)


@router.patch("/projects/{project_id}", response_model=ProjectSummary, operation_id="updateProject")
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
