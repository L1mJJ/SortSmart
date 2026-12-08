import json
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image

from backend.app import config
from backend.app.services.classification_service import ClassifierUnavailable
from backend.app.services.guidance_service import get_guidance


@pytest.fixture
def valid_upload():
    with BytesIO() as buffer, Image.new("RGB", (2, 2)) as image:
        image.save(buffer, format="PNG")
        return ("upload.png", buffer.getvalue(), "Image/PNG; example=test")


@pytest.fixture
def candidate():
    return {
        "item": "Test item",
        "category": "plastic",
        "explanation": "Simulated response for testing.",
        "uncertain": False,
    }


@pytest.fixture
def provider(monkeypatch, candidate):
    classifier = Mock()
    classifier.name = "test"
    classifier.classify.return_value = candidate
    monkeypatch.setattr(config, "get_classification_provider", lambda: classifier)
    return classifier


@pytest.mark.parametrize("category", ["plastic", "paper", "cardboard", "glass", "metal", "general_waste"])
def test_supported_categories_and_uncertainty(client, valid_upload, candidate, provider, category):
    candidate.update(category=category, uncertain=True)

    response = client.post("/api/classify", files={"image": valid_upload})

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "result": candidate,
        "guidance": get_guidance("general_waste").model_dump(),
    }
    provider.classify.assert_called_once_with(valid_upload[1], "image/png")


@pytest.mark.parametrize("category", ["plastic", "paper", "cardboard", "glass", "metal", "general_waste"])
def test_confident_classification_uses_category_guidance(client, valid_upload, candidate, provider, category):
    candidate["category"] = category

    response = client.post("/api/classify", files={"image": valid_upload})

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "result": candidate,
        "guidance": get_guidance(category).model_dump(),
    }


def assert_invalid_response(response):
    assert response.status_code == 502
    assert response.json() == {"detail": "Classification provider returned an invalid response"}
    assert "X-SortSmart-Classifier" not in response.headers


@pytest.mark.parametrize("field", ["item", "category", "explanation", "uncertain"])
def test_missing_response_field(client, valid_upload, candidate, provider, field):
    del candidate[field]

    assert_invalid_response(client.post("/api/classify", files={"image": valid_upload}))


@pytest.mark.parametrize(("field", "value"), [
    ("category", "organic"),
    ("category", 1),
    ("item", 123),
    ("item", ""),
    ("item", "  "),
    ("explanation", ["text"]),
    ("explanation", ""),
    ("explanation", "  "),
    ("uncertain", "false"),
    ("uncertain", 0),
])
def test_invalid_response_field(client, valid_upload, candidate, provider, field, value):
    candidate[field] = value

    assert_invalid_response(client.post("/api/classify", files={"image": valid_upload}))


@pytest.mark.parametrize("result", [None, [], "unstructured text"])
def test_invalid_provider_response(client, valid_upload, provider, result):
    provider.classify.return_value = result

    assert_invalid_response(client.post("/api/classify", files={"image": valid_upload}))


@pytest.mark.parametrize("error", [ClassifierUnavailable, RuntimeError])
def test_provider_failure(client, valid_upload, provider, error):
    provider.classify.side_effect = error("internal provider details")

    response = client.post("/api/classify", files={"image": valid_upload})

    assert response.status_code == 503
    assert response.json() == {"detail": "Classification service is unavailable"}


@pytest.mark.parametrize("setting", [None, "", "unknown", "gemini"])
def test_provider_not_configured(client, monkeypatch, valid_upload, setting):
    if setting is None:
        monkeypatch.delenv("SORTSMART_CLASSIFIER", raising=False)
    else:
        monkeypatch.setenv("SORTSMART_CLASSIFIER", setting)

    response = client.post("/api/classify", files={"image": valid_upload})

    assert response.status_code == 503
    assert response.json() == {"detail": "Classification service is unavailable"}
    assert "X-SortSmart-Classifier" not in response.headers


@pytest.mark.parametrize(("uncertain", "guidance_category"), [(False, "cardboard"), (True, "general_waste")])
def test_gemini_classification_returns_guidance(
    client, monkeypatch, valid_upload, candidate, gemini_client, uncertain, guidance_category
):
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    candidate.update(category="cardboard", uncertain=uncertain)
    gemini_client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(candidate))

    response = client.post("/api/classify", files={"image": valid_upload})

    assert response.status_code == 200
    assert response.headers["X-SortSmart-Classifier"] == "gemini"
    assert response.json() == {
        "success": True,
        "result": candidate,
        "guidance": get_guidance(guidance_category).model_dump(),
    }


@pytest.mark.parametrize(("data", "media_type", "status_code"), [
    (b"", "image/png", 400),
    (b"not an image", "image/png", 400),
    (b"data", "application/octet-stream", 415),
    (b"x" * 5_242_881, "image/png", 413),
])
def test_invalid_upload_skips_provider(client, provider, data, media_type, status_code):
    response = client.post(
        "/api/classify", files={"image": ("upload.png", data, media_type)}
    )

    assert response.status_code == status_code
    provider.classify.assert_not_called()
