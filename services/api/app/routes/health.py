from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app import __version__

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: Literal["dataanalix-api"]
    version: str


@router.get("/health", response_model=HealthResponse, operation_id="getHealth")
def get_health() -> HealthResponse:
    """Liveness only: it does not check external dependencies (there are none yet)."""
    return HealthResponse(status="ok", service="dataanalix-api", version=__version__)
