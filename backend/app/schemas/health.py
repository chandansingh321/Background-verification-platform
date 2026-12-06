from enum import Enum
from typing import Literal

from pydantic import BaseModel


class DependencyStatus(str, Enum):
    OK = "ok"
    UNAVAILABLE = "unavailable"


class HealthChecks(BaseModel):
    api: DependencyStatus
    mongodb: DependencyStatus


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    environment: str
    checks: HealthChecks


class LivenessResponse(BaseModel):
    status: Literal["ok"]
    service: str
    environment: str
