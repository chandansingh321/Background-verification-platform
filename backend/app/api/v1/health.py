from fastapi import APIRouter, Response, status

from app.config.database import mongo
from app.schemas.health import HealthResponse, LivenessResponse
from app.services.health import build_health_report, build_liveness_report

router = APIRouter(tags=["health"])


@router.get("/health/live", response_model=LivenessResponse)
async def read_liveness() -> LivenessResponse:
    return build_liveness_report()


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
)
async def read_health(response: Response) -> HealthResponse:
    report = await build_health_report(mongo)
    if report.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return report
