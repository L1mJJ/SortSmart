from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image


ALLOWED_ORIGIN = "http://localhost:5173"
DISALLOWED_ORIGIN = "http://127.0.0.1:5173"


@pytest.fixture
def cors_client(app_factory, monkeypatch):
    monkeypatch.setenv("SORTSMART_ALLOWED_ORIGINS", ALLOWED_ORIGIN)
    return TestClient(app_factory())


@pytest.mark.parametrize(("method", "path"), [("GET", "/api/health"), ("POST", "/api/classify")])
def test_allowed_preflight(cors_client, method, path):
    response = cors_client.options(
        path,
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == ALLOWED_ORIGIN
    assert response.headers["Access-Control-Allow-Methods"] == "GET, POST"
    assert "content-type" in response.headers["Access-Control-Allow-Headers"].lower()
    assert "Access-Control-Allow-Credentials" not in response.headers


@pytest.mark.parametrize(
    ("origin", "method", "requested_header"),
    [
        (DISALLOWED_ORIGIN, "POST", "content-type"),
        (ALLOWED_ORIGIN, "PUT", "content-type"),
        (ALLOWED_ORIGIN, "POST", "x-unapproved-header"),
    ],
)
def test_disallowed_preflight(cors_client, origin, method, requested_header):
    response = cors_client.options(
        "/api/classify",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": requested_header,
        },
    )
    assert response.status_code == 400
    if origin == DISALLOWED_ORIGIN:
        assert "Access-Control-Allow-Origin" not in response.headers


def test_allowed_origin_can_read_mock_classifier_header(cors_client, monkeypatch):
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "mock")
    with BytesIO() as buffer, Image.new("RGB", (2, 2)) as image:
        image.save(buffer, format="PNG")
        response = cors_client.post(
            "/api/classify",
            files={"image": ("test.png", buffer.getvalue(), "image/png")},
            headers={"Origin": ALLOWED_ORIGIN},
        )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.headers["Access-Control-Allow-Origin"] == ALLOWED_ORIGIN
    assert response.headers["Access-Control-Expose-Headers"] == "X-SortSmart-Classifier"
    assert response.headers["X-SortSmart-Classifier"] == "mock"
    assert "Access-Control-Allow-Credentials" not in response.headers


def test_disallowed_origin_cannot_read_health_response(cors_client):
    response = cors_client.get("/api/health", headers={"Origin": DISALLOWED_ORIGIN})
    assert response.status_code == 200
    assert "Access-Control-Allow-Origin" not in response.headers


def test_default_configuration_denies_cross_origin_access(client):
    headers = {"Origin": ALLOWED_ORIGIN}
    response = client.get("/api/health", headers=headers)
    preflight = client.options(
        "/api/classify",
        headers={**headers, "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 200
    assert "Access-Control-Allow-Origin" not in response.headers
    assert preflight.status_code == 405
    assert "Access-Control-Allow-Origin" not in preflight.headers


@pytest.mark.parametrize("origin", [None, "http://testserver"])
def test_same_origin_and_non_cors_requests_work(cors_client, origin):
    headers = {"Origin": origin} if origin else {}
    for path in ("/docs", "/openapi.json", "/api/health"):
        response = cors_client.get(path, headers=headers)
        assert response.status_code == 200
        assert "Access-Control-Allow-Origin" not in response.headers
