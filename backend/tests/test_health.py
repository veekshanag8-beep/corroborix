from fastapi.testclient import TestClient

from corroborix.api.app import app


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "corroborix",
        "level": 2,
        "version": "2.0.0",
    }
