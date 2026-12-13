"""Application factory."""

import logging

from fastapi import FastAPI

from app import __version__
from app.ai.registry import create_provider
from app.config import Settings, get_settings
from app.routes import health

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)

    expose_docs = settings.app_env != "production"
    app = FastAPI(
        title="DATAANALIX API",
        version=__version__,
        docs_url="/docs" if expose_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if expose_docs else None,
    )
    app.state.settings = settings
    # Built at startup so that a misconfigured provider fails immediately.
    app.state.ai_provider = create_provider(settings.ai_provider)
    app.include_router(health.router, prefix=API_PREFIX)
    return app


app = create_app()
