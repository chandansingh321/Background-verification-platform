from typing import Protocol

from app.config.settings import get_settings
from app.schemas.health import (
    DependencyStatus,
    HealthChecks,
    HealthResponse,
    LivenessResponse,
)


class DatabasePing(Protocol):
    async def ping(self) -> bool:
        """Return whether the database accepted a ping."""


def build_liveness_report() -> LivenessResponse:
    """Process is running. This check does not call MongoDB."""
    settings = get_settings()
    return LivenessResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.environment,
    )


async def build_health_report(database: DatabasePing) -> HealthResponse:
    """Readiness includes MongoDB because the API cannot serve the product without it."""
    settings = get_settings()
    mongodb_ok = await database.ping()
    return HealthResponse(
        status="ok" if mongodb_ok else "degraded",
        service=settings.app_name,
        environment=settings.environment,
        checks=HealthChecks(
            api=DependencyStatus.OK,
            mongodb=DependencyStatus.OK if mongodb_ok else DependencyStatus.UNAVAILABLE,
        ),
    )
