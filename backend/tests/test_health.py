from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config.database import mongo
from app.main import app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    async def connect() -> None:
        return None

    async def close() -> None:
        return None

    async def ping() -> bool:
        return True

    monkeypatch.setattr(mongo, "connect", connect)
    monkeypatch.setattr(mongo, "close", close)
    monkeypatch.setattr(mongo, "ping", ping)

    with TestClient(app) as test_client:
        yield test_client


def test_liveness_does_not_ping_mongodb(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def ping() -> bool:
        raise AssertionError("liveness must not ping MongoDB")

    monkeypatch.setattr(mongo, "ping", ping)
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["x-request-id"]


def test_health_is_ok_when_mongodb_responds(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"] == {"api": "ok", "mongodb": "ok"}


def test_health_is_degraded_when_mongodb_is_down(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def ping() -> bool:
        return False

    monkeypatch.setattr(mongo, "ping", ping)
    response = client.get("/api/v1/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["api"] == "ok"
    assert body["checks"]["mongodb"] == "unavailable"


def test_unknown_route_uses_safe_error_shape(client: TestClient) -> None:
    response = client.get("/api/v1/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert "traceback" not in response.text.lower()
