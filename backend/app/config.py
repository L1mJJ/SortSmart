import os

from .services.classification_service import ClassificationProvider
from .services.mock_classifier import MockClassifier


def get_classification_provider() -> ClassificationProvider | None:
    if os.getenv("SORTSMART_CLASSIFIER") == "mock":
        return MockClassifier()
    return None
