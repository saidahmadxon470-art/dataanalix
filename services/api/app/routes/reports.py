from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.dependencies import AccessToken, DbSession, PageParams, get_principal
from app.file_cleanup import CleansUpFiles
from app.models import Principal
from app.reports import service
from app.routes.preview import indexed_file
from app.schemas.common import Listing
from app.schemas.reports import Report, ReportCreate, ReportListItem, SalesColumnsGuess

router = APIRouter(tags=["reports"])
Caller = Annotated[Principal, Depends(get_principal)]


@router.get(
    "/datasets/{dataset_id}/report-columns",
    response_model=SalesColumnsGuess,
    operation_id="guessSalesColumns",
)
def sales_columns(
    dataset_id: UUID,
    request: Request,
    principal: Caller,
    token: AccessToken,
    sheet: Annotated[
        int | None, Query(ge=0, le=49, description="Left out, the likeliest one is taken")
    ] = None,
):
    """The sheet and the columns a sales report would use, and how they were read."""
    database, dataset, build = indexed_file(request, principal, token, dataset_id)
    profile = service.stored_profile(database, principal, dataset)
    return service.guess_columns(request.app.state.previews, build, dataset, sheet, profile)


@router.post(
    "/datasets/{dataset_id}/reports",
    response_model=Report,
    status_code=201,
    operation_id="createReport",
    dependencies=[CleansUpFiles],
)
def create_report(
    dataset_id: UUID, body: ReportCreate, request: Request, principal: Caller, token: AccessToken
):
    """Makes a PDF and an Excel report from calculations on this dataset. Owner only."""
    database, dataset, build = indexed_file(request, principal, token, dataset_id)
    state = request.app.state
    return service.generate(
        database=database, principal=principal, token=token, storage=state.storage,
        cache=state.previews, build=build, ai=state.ai, settings=state.settings,
        dataset=dataset, body=body, meter=state.meter,
    )  # fmt: skip


@router.get("/reports", response_model=Listing[ReportListItem], operation_id="listReports")
def list_reports(
    db: DbSession,
    page: PageParams,
    q: Annotated[str | None, Query(max_length=100, description="Title, dataset or project")] = None,
    dataset_id: UUID | None = None,
    project_id: UUID | None = None,
    kind: Literal["sales", "runs"] | None = None,
    sort: Literal["created", "title"] = "created",
    desc: bool = True,
):
    """Across every workspace of the signed-in user, newest first."""
    items, total = service.search(
        db, limit=page.limit, offset=page.offset, q=q, dataset_id=dataset_id,
        project_id=project_id, kind=kind, sort=sort, descending=desc,
    )  # fmt: skip
    return {"items": items, "limit": page.limit, "offset": page.offset, "total": total}


@router.get("/reports/{report_id}", response_model=Report, operation_id="getReport")
def get_report(report_id: UUID, db: DbSession):
    row = service.get(db, report_id)
    return {**dict(row), "outline": service.outline(row["content"], row["language"])}


@router.get(
    "/reports/{report_id}/file",
    response_class=StreamingResponse,
    responses={200: {"content": {"application/pdf": {}, "application/octet-stream": {}}}},
    operation_id="downloadReport",
)
def download_report(
    report_id: UUID,
    request: Request,
    db: DbSession,
    token: AccessToken,
    format: Literal["pdf", "xlsx"] = "pdf",  # noqa: A002
):
    """The stored PDF or Excel file, exactly as it was made."""
    chunks, media_type, name = service.open_file(
        db, request.app.state.storage, token, report_id, format
    )
    return StreamingResponse(
        chunks,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{name}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/reports/{report_id}",
    status_code=204,
    operation_id="deleteReport",
    dependencies=[CleansUpFiles],
)
def delete_report(report_id: UUID, db: DbSession):
    """Deletes the report and queues its files for removal."""
    service.delete(db, report_id)
