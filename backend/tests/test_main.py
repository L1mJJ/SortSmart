from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_root():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to SortSmart API"}


def test_health():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "SortSmart API"}


def test_swagger_ui():
    response = client.get("/docs")

    assert response.status_code == 200
    assert "Swagger UI" in response.text
