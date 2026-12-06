import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.config.database import mongo
from app.config.settings import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import RequestLoggingMiddleware

logger = get_logger(__name__)


async def _relay_outbox(interval_seconds: int) -> None:
    from app.services.workflow import relay_pending_jobs

    while True:
        await asyncio.sleep(interval_seconds)
        try:
            if await mongo.ping():
                await relay_pending_jobs()
        except Exception:
            logger.warning("Outbox relay could not publish pending jobs")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await mongo.connect()
    relay = asyncio.create_task(_relay_outbox(get_settings().outbox_relay_seconds))
    try:
        yield
    finally:
        relay.cancel()
        await mongo.close()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings)
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        lifespan=lifespan,
    )
    register_exception_handlers(application)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Added last so it wraps CORS and records the status that leaves the process.
    application.add_middleware(RequestLoggingMiddleware)
    application.include_router(api_router, prefix=settings.api_v1_prefix)
    logger.info("API configured for %s", settings.environment)
    return application


app = create_app()
