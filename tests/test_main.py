from fastapi.testclient import TestClient

from app.main import create_app


def test_health_returns_200():
    client = TestClient(create_app(check_profile=False))
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
