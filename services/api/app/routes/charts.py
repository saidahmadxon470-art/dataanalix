from typing import Annotated
from uuid import UUID

from dataanalix_engine import analytics
from fastapi import APIRouter, Depends, Query, Request, Response

from app.charts import service
from app.dependencies import AccessToken, PageParams, get_database, get_principal
from app.models import Principal
from app.routes.preview import indexed_file
from app.schemas.charts import (
    Chart,
    ChartCreate,
    ChartData,
    ChartListItem,
    ChartRequest,
    ChartUpdate,
)
from app.schemas.common import Listing

router = APIRouter(tags=["charts"])
Caller = Annotated[Principal, Depends(get_principal)]


def _draw(request: Request, principal: Principal, token: str, dataset_id: UUID, config: dict):
    database, dataset, build = indexed_file(request, principal, token, dataset_id)
    settings = request.app.state.settings
    limits = analytics.Limits(
        seconds=settings.analysis_max_seconds, memory_mb=settings.analysis_memory_mb
    )
    answer = service.data(request.app.state.previews, build, dataset, config, limits)
    return database, dataset, answer


@router.post(
    "/datasets/{dataset_id}/charts/data", response_model=ChartData, operation_id="chartData"
)
def chart_data(
    dataset_id: UUID,
    body: ChartRequest,
    request: Request,
    principal: Caller,
    token: AccessToken,
):
    """The values a chart shows, calculated now. Ask again while `preparing`."""
    return _draw(request, principal, token, dataset_id, body.config.model_dump(exclude_none=True))[
        2
    ]


@router.post(
    "/datasets/{dataset_id}/charts",
    response_model=Chart,
    status_code=201,
    operation_id="createChart",
)
def create_chart(
    dataset_id: UUID,
    body: ChartCreate,
    request: Request,
    principal: Caller,
    token: AccessToken,
):
    config = body.config.model_dump(exclude_none=True)
    database, dataset, answer = _draw(request, principal, token, dataset_id, config)
    service.require_drawable(answer)
    return service.create(database, principal, dataset, body.name, config)


def _listing(request, principal, page, **filters):
    items, total = service.search(
        get_database(request), principal, limit=page.limit, offset=page.offset, **filters
    )
    return {"items": items, "limit": page.limit, "offset": page.offset, "total": total}


@router.get(
    "/datasets/{dataset_id}/charts",
    response_model=Listing[ChartListItem],
    operation_id="listCharts",
)
def list_charts(
    dataset_id: UUID,
    request: Request,
    principal: Caller,
    page: PageParams,
    q: Annotated[str | None, Query(max_length=100)] = None,
    sort: service.Sort = "updated",
    desc: bool = True,
):
    return _listing(
        request, principal, page, dataset_id=dataset_id, q=q, sort=sort, descending=desc
    )


@router.get("/charts", response_model=Listing[ChartListItem], operation_id="listAllCharts")
def list_all_charts(
    request: Request,
    principal: Caller,
    page: PageParams,
    q: Annotated[str | None, Query(max_length=100, description="Chart, dataset or project")] = None,
    project_id: UUID | None = None,
    dataset_id: UUID | None = None,
    chart_type: Annotated[str | None, Query(max_length=30, alias="type")] = None,
    sort: service.Sort = "updated",
    desc: bool = True,
):
    """Across every workspace of the signed-in user, with the dataset and project of each."""
    return _listing(
        request,
        principal,
        page,
        q=q,
        project_id=project_id,
        dataset_id=dataset_id,
        chart_type=chart_type,
        sort=sort,
        descending=desc,
    )


@router.get("/charts/{chart_id}", response_model=Chart, operation_id="getChart")
def get_chart(chart_id: UUID, request: Request, principal: Caller):
    return service.get(get_database(request), principal, chart_id)


@router.patch("/charts/{chart_id}", response_model=Chart, operation_id="updateChart")
def update_chart(
    chart_id: UUID,
    body: ChartUpdate,
    request: Request,
    principal: Caller,
    token: AccessToken,
):
    database = get_database(request)
    chart = service.get(database, principal, chart_id)  # 404 for anyone else's
    config = None
    if body.config is not None:
        config = body.config.model_dump(exclude_none=True)
        _, _, answer = _draw(request, principal, token, chart["dataset_id"], config)
        service.require_drawable(answer)
    return service.update(database, principal, chart_id, body.name, config)


@router.delete("/charts/{chart_id}", status_code=204, operation_id="deleteChart")
def delete_chart(chart_id: UUID, request: Request, principal: Caller):
    service.delete(get_database(request), principal, chart_id)
    return Response(status_code=204)
