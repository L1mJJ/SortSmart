import json
from types import SimpleNamespace

import pytest

from backend.app.schemas import ClassificationResult
from backend.app.services.classification_service import (
    ClassifierUnavailable,
    InvalidClassificationResponse,
)
from backend.app.services.gemini_classifier import GeminiClassifier


@pytest.fixture
def candidate():
    return {
        "item": "Test item",
        "category": "metal",
        "explanation": "Simulated image classification.",
        "uncertain": False,
    }


@pytest.fixture
def classifier(gemini_client):
    classifier = GeminiClassifier(api_key="test-key")
    yield classifier
    classifier.close()


@pytest.mark.parametrize("category", ["plastic", "paper", "cardboard", "glass", "metal", "general_waste"])
@pytest.mark.parametrize("uncertain", [False, True])
def test_gemini_classifier_returns_valid_result(classifier, gemini_client, candidate, category, uncertain):
    candidate.update(category=category, uncertain=uncertain)
    gemini_client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(candidate))

    result = classifier.classify(b"fake-image-bytes", "image/jpeg")

    assert isinstance(result, ClassificationResult)
    assert result.model_dump() == candidate
    assert result.uncertain is uncertain
    request = gemini_client.models.generate_content.call_args.kwargs
    assert request["config"].response_schema is ClassificationResult
    assert request["config"].response_mime_type == "application/json"
    assert request["contents"][0].inline_data.data == b"fake-image-bytes"
    assert request["contents"][0].inline_data.mime_type == "image/jpeg"


def test_gemini_classifier_missing_key_raises_unavailable():
    classifier = GeminiClassifier(api_key="")
    with pytest.raises(ClassifierUnavailable):
        classifier.classify(b"fake-image-bytes", "image/png")


@pytest.mark.parametrize("text", [None, "", "   ", "not-valid-json", "[]", "{}"])
def test_gemini_classifier_invalid_json_raises_invalid_response(classifier, gemini_client, text):
    gemini_client.models.generate_content.return_value = SimpleNamespace(text=text)

    with pytest.raises(InvalidClassificationResponse):
        classifier.classify(b"fake-image-bytes", "image/webp")


@pytest.mark.parametrize(
    ("field", "value"),
    [("category", "e_waste"), ("category", "organic"), ("uncertain", "false"), ("item", "  ")],
)
def test_gemini_classifier_rejects_invalid_fields(classifier, gemini_client, candidate, field, value):
    candidate[field] = value
    gemini_client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(candidate))

    with pytest.raises(InvalidClassificationResponse):
        classifier.classify(b"fake-image-bytes", "image/png")


def test_gemini_api_failure_raises_unavailable_after_retry(classifier, gemini_client):
    generate = gemini_client.models.generate_content
    generate.side_effect = TimeoutError("Simulated Gemini timeout")

    with pytest.raises(ClassifierUnavailable, match="Gemini classification request failed"):
        classifier.classify(b"fake-image-bytes", "image/png")

    assert generate.call_count == 2
