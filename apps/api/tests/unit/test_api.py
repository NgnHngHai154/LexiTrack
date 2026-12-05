from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_and_core_routes_are_registered():
    with TestClient(app) as client:
        response = client.get("/health")
        schema = client.get("/openapi.json").json()

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "/api/v1/auth/register" in schema["paths"]
    assert "/api/v1/dictionary/search" in schema["paths"]
    assert "/api/v1/learning/sessions" in schema["paths"]
    assert "/api/v1/review/submit" in schema["paths"]
    assert "/api/v1/statistics/dashboard" in schema["paths"]
