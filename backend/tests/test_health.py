from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings


client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == (
        "EnterpriseOS AI Backend is running"
    )


def test_health_endpoint():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_health_response_structure():
    response = client.get("/api/v1/health")
    data = response.json()

    assert data["service"] == settings.APP_NAME
    assert data["version"] == settings.APP_VERSION
    assert data["environment"] == settings.APP_ENV


def test_invalid_endpoint():
    response = client.get("/api/v1/invalid")

    assert response.status_code == 404