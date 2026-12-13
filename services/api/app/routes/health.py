from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app import __version__
from app.db.database import Database
from app.dependencies import get_database

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: Literal["dataanalix-api"]
    version: str


@router.get("/health", response_model=HealthResponse, operation_id="getHealth")
def get_health() -> HealthResponse:
    """Liveness only: it does not check external dependencies (see /health/ready)."""
    return HealthResponse(status="ok", service="dataanalix-api", version=__version__)


class ReadinessResponse(BaseModel):
    status: Literal["ready"]


@router.get("/health/ready", response_model=ReadinessResponse, operation_id="getReadiness")
def get_readiness(database: Annotated[Database, Depends(get_database)]) -> ReadinessResponse:
    """Can the API reach its database? Responds 503 if not."""
    database.ping()
    return ReadinessResponse(status="ready")
