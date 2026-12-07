from types import SimpleNamespace
import pytest

from backend.app.schemas import ClassificationResult
from backend.app.services.classification_service import (
    ClassifierUnavailable,
    InvalidClassificationResponse,
)
from backend.app.services.gemini_classifier import GeminiClassifier


def test_gemini_classifier_returns_valid_result(monkeypatch):
    fake_response = SimpleNamespace(
        text='{"item": "Aluminum can", "category": "metal", "explanation": "Clean metal beverage can.", "uncertain": false}'
    )

    class FakeModels:
        def generate_content(self, **kwargs):
            return fake_response

    class FakeClient:
        def __init__(self, **kwargs):
            self.models = FakeModels()

        def close(self):
            pass

    monkeypatch.setattr("backend.app.services.gemini_classifier.genai.Client", FakeClient)

    classifier = GeminiClassifier(api_key="test-key")
    result = classifier.classify(b"fake-image-bytes", "image/jpeg")

    assert isinstance(result, ClassificationResult)
    assert result.category == "metal"
    assert result.uncertain is False
    classifier.close()


def test_gemini_classifier_missing_key_raises_unavailable():
    classifier = GeminiClassifier(api_key="")
    with pytest.raises(ClassifierUnavailable):
        classifier.classify(b"fake-image-bytes", "image/png")


def test_gemini_classifier_invalid_json_raises_invalid_response(monkeypatch):
    fake_response = SimpleNamespace(text="not-valid-json")

    class FakeModels:
        def generate_content(self, **kwargs):
            return fake_response

    class FakeClient:
        def __init__(self, **kwargs):
            self.models = FakeModels()

        def close(self):
            pass

    monkeypatch.setattr("backend.app.services.gemini_classifier.genai.Client", FakeClient)

    classifier = GeminiClassifier(api_key="test-key")
    with pytest.raises(InvalidClassificationResponse):
        classifier.classify(b"fake-image-bytes", "image/webp")
