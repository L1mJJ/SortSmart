def test_root(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to SortSmart API"}


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "SortSmart API"}


def test_swagger_ui(client):
    response = client.get("/docs")

    assert response.status_code == 200
    assert "Swagger UI" in response.text
