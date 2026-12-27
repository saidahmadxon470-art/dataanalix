"""Draws charts from the caller's own data and keeps their descriptions."""

import json
from typing import Literal
from uuid import UUID

from dataanalix_engine import analytics

from app.analysis import service as analysis
from app.charts import rules
from app.db import crud
from app.db.database import Database, Row
from app.db.listing import Conditions, direction, fetch
from app.errors import AnalysisRejected, ChartRejected
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed

TABLE = "charts"


def data(cache: PreviewCache, build, dataset: Row, config: dict, limits: analytics.Limits) -> dict:
    """The values a chart would show. Nothing is saved and nothing enters the history."""
    answer = {
        "source": {
            "dataset_id": dataset["id"],
            "parent_id": dataset["parent_id"],
            "content_sha256": dataset["content_sha256"],
            "sheet": config["sheet"],
        }
    }
    path, failure = indexed(cache, build, dataset)
    if failure:
        return answer | {"status": "failed", "error_code": failure}
    if path is None:
        return answer | {"status": "preparing"}

    try:
        sheets = index.read_meta(path)
        if config["sheet"] >= len(sheets) or not sheets[config["sheet"]]["columns"]:
            raise analytics.AnalyticsError("analysis_bad_parameter")
        types = [column["type"] for column in sheets[config["sheet"]]["columns"]]
        operation, parameters = rules.plan(config, types)
    except (rules.NotSuitable, analytics.AnalyticsError) as exc:
        return answer | {"status": "failed", "error_code": exc.code, "error_column": exc.column}

    outcome = analysis.execute(
        path, config["sheet"], operation, parameters, config["filters"], limits, dataset=dataset
    )
    if outcome["status"] == "succeeded":
        try:
            rules.check_result(config, outcome["data"])
        except rules.NotSuitable as exc:
            outcome = {"status": "failed", "error_code": exc.code, "error_column": exc.column}
    return answer | outcome


def require_drawable(answer: dict) -> None:
    """Only a chart that can be drawn now is saved."""
    if answer["status"] == "preparing":
        raise ChartRejected("chart_not_ready")
    if answer["status"] == "failed":
        code = answer["error_code"]
        if code.startswith("chart_"):
            raise ChartRejected(code)
        if code.startswith("analysis_"):
            raise AnalysisRejected(code)
        raise ChartRejected("chart_unreadable_file")


def create(database: Database, principal: Principal, dataset: Row, name: str, config: dict) -> Row:
    with database.session(principal) as db:
        return db.one(
            "insert into public.charts (workspace_id, dataset_id, name, config)"
            " values (:workspace, :dataset, :name, cast(:config as jsonb)) returning *",
            workspace=dataset["workspace_id"],
            dataset=dataset["id"],
            name=name,
            config=json.dumps(config),
        )


def update(
    database: Database, principal: Principal, chart_id: UUID, name: str | None, config: dict | None
) -> Row:
    with database.session(principal) as db:
        row = db.one(
            "update public.charts set name = coalesce(cast(:name as text), name),"
            " config = coalesce(cast(:config as jsonb), config) where id = :id returning *",
            id=chart_id,
            name=name,
            config=None if config is None else json.dumps(config),
        )
    return crud.found(row)


def get(database: Database, principal: Principal, chart_id: UUID) -> Row:
    with database.session(principal) as db:
        return crud.get(db, TABLE, chart_id)


def list_charts(
    database: Database,
    principal: Principal,
    limit: int,
    offset: int,
    dataset_id: UUID | None = None,
) -> list[Row]:
    with database.session(principal) as db:
        if dataset_id is None:
            return crud.list_rows(db, TABLE, limit, offset)  # RLS: the caller's own
        crud.get(db, "datasets", dataset_id)  # 404 for anyone else's
        return crud.list_rows(db, TABLE, limit, offset, where=("dataset_id", dataset_id))


def delete(database: Database, principal: Principal, chart_id: UUID) -> None:
    with database.session(principal) as db:
        crud.delete(db, TABLE, chart_id)


SORTS = {"updated": "c.updated_at", "created": "c.created_at", "name": "lower(c.name)"}
Sort = Literal["updated", "created", "name"]
COLUMNS = """
  c.*, d.name as dataset_name, d.status as dataset_status, d.project_id, p.name as project_name
"""
SOURCE = """
  public.charts c
  join public.datasets d on d.id = c.dataset_id
  join public.projects p on p.id = d.project_id
"""


def search(
    database: Database,
    principal: Principal,
    *,
    limit: int,
    offset: int,
    q: str | None = None,
    dataset_id: UUID | None = None,
    project_id: UUID | None = None,
    chart_type: str | None = None,
    sort: Sort = "updated",
    descending: bool = True,
) -> tuple[list[Row], int]:
    """Charts with the dataset and project they were made from."""
    with database.session(principal) as db:
        if dataset_id is not None:
            crud.get(db, "datasets", dataset_id)  # 404 for anyone else's
        if project_id is not None:
            crud.get(db, "projects", project_id)
        conditions = Conditions()
        conditions.add_if(dataset_id, "c.dataset_id = :dataset", "dataset")
        conditions.add_if(project_id, "d.project_id = :project", "project")
        conditions.add_if(chart_type, "c.config ->> 'type' = :chart_type", "chart_type")
        conditions.search(q, "c.name", "d.name", "p.name")
        return fetch(
            db,
            columns=COLUMNS,
            source=SOURCE,
            conditions=conditions,
            order=f"{SORTS[sort]} {direction(descending)}, c.id",
            limit=limit,
            offset=offset,
        )
