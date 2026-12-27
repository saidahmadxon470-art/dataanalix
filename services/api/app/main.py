"""Application factory."""

import asyncio
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from jwt import PyJWKClient

from app import __version__, logs, security
from app.ai.registry import create_provider
from app.ai.service import AIService
from app.analysis import service as analysis_service
from app.auth.codes import SignInCodes
from app.auth.telegram import TelegramBot
from app.auth.tokens import TokenVerifier
from app.cleaning import service as cleaning_service
from app.config import Settings, get_settings
from app.dashboard import service as dashboards
from app.db.database import Database
from app.errors import register_error_handlers
from app.preview.cache import PreviewCache
from app.ratelimit import RateLimiter
from app.reports import service as reports_service
from app.routes import (
    activity,
    ai,
    analysis,
    analysis_runs,
    analyst,
    charts,
    cleaning,
    combining,
    dashboard,
    datasets,
    evaluation,
    feedback,
    health,
    knowledge,
    me,
    overview,
    preview,
    profiling,
    projects,
    reports,
    telegram,
    upkeep,
    uploads,
    usage,
    verification,
    workspaces,
)
from app.schemas.common import ErrorResponse
from app.uploads.storage import Storage
from app.usage.meter import Meter
from app.verification import service as verification_service

API_PREFIX = "/api/v1"
# An upload holds up to MAX_UPLOAD_MB of temporary disk while it is checked: UPLOAD_PARALLEL.
ERROR_RESPONSES = {code: {"model": ErrorResponse} for code in (401, 404, 422, 503)}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logs.configure(settings.log_level, settings.log_format)
    # The HTTP client logs every address it calls; those carry user and file ids and, for
    # Telegram, the token of the bot.
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    database = None
    if settings.database_url:
        database = Database(settings.database_url.get_secret_value(), settings.database_pool_size)

    token_verifier = None
    if settings.jwks_url:
        keys = PyJWKClient(settings.jwks_url, timeout=5)
        token_verifier = TokenVerifier(keys, settings.jwt_issuer)

    storage = None
    if settings.supabase_url and settings.supabase_publishable_key:
        storage = Storage(settings.supabase_url, settings.supabase_publishable_key)

    bot = None
    if settings.telegram_bot_token:
        bot = TelegramBot(
            settings.telegram_bot_token.get_secret_value(),
            SignInCodes(database),
            settings.telegram_api_url,
            settings.telegram_webhook_url,
        )

    previews = PreviewCache(
        settings.preview_cache_dir,
        settings.preview_cache_mb * 1024 * 1024,
        workers=settings.preview_workers,
        wait_seconds=settings.preview_wait_seconds,
    )
    analysis_service.set_parallel(settings.analysis_parallel)
    verification_service.set_parallel(settings.verification_parallel)
    reports_service.set_parallel(settings.report_parallel)
    cleaning_service.set_parallel(settings.cleaning_parallel)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        listening = asyncio.create_task(bot.run()) if bot and not bot.webhook_url else None
        yield
        if listening:
            listening.cancel()
            await asyncio.wait([listening])
        previews.close()  # before what a build in progress still uses
        if database:
            database.close()
        if storage:
            storage.close()

    expose_docs = settings.app_env != "production"
    app = FastAPI(
        title="DATAANALIX API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if expose_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if expose_docs else None,
    )
    app.state.settings = settings
    app.state.database = database
    app.state.token_verifier = token_verifier
    app.state.storage = storage
    app.state.previews = previews
    app.state.dashboards = dashboards.Memory()
    app.state.telegram = bot
    app.state.upload_slots = threading.BoundedSemaphore(settings.upload_parallel)
    app.state.request_limiter = RateLimiter(settings.api_requests_per_minute)
    # Security events are written by the signed-in user's own call: a few a minute is plenty.
    app.state.event_limiter = RateLimiter(10)
    # Built at startup so that a misconfigured provider fails immediately.
    app.state.ai_provider = create_provider(settings.ai_provider, settings)
    app.state.meter = (
        Meter(database, ai_global_daily=settings.ai_global_daily_requests) if database else None
    )
    app.state.ai = AIService(
        app.state.ai_provider,
        database,
        app.state.meter,
        max_input_chars=settings.ai_max_input_chars,
        max_output_tokens=settings.ai_max_output_tokens,
        requests_per_minute=settings.ai_requests_per_minute,
    )

    register_error_handlers(app)
    security.install(app)
    app.include_router(health.router, prefix=API_PREFIX)
    for module in (
        telegram,
        upkeep,
        me,
        overview,
        activity,
        analyst,
        ai,
        workspaces,
        projects,
        datasets,
        uploads,
        preview,
        profiling,
        cleaning,
        combining,
        analysis,
        analysis_runs,
        charts,
        dashboard,
        evaluation,
        knowledge,
        verification,
        reports,
        usage,
        feedback,
    ):
        app.include_router(module.router, prefix=API_PREFIX, responses=ERROR_RESPONSES)
    return app


app = create_app()
