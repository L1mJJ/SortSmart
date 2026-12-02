from typing import Protocol

from pydantic import ValidationError

from ..schemas import ClassificationResult


class ClassificationProvider(Protocol):
    name: str

    def classify(self, image_bytes: bytes, media_type: str) -> object:
        """Return a candidate classification result for validation."""
        ...


class ClassifierUnavailable(Exception):
    """The provider could not perform classification."""


class InvalidClassificationResponse(Exception):
    """The provider returned an invalid classification."""


def classify_image(
    provider: ClassificationProvider, image_bytes: bytes, media_type: str
) -> ClassificationResult:
    try:
        result = provider.classify(image_bytes, media_type)
    except (InvalidClassificationResponse, ClassifierUnavailable):
        raise
    except Exception as exc:
        raise ClassifierUnavailable from exc

    try:
        return ClassificationResult.model_validate(result)
    except ValidationError as exc:
        raise InvalidClassificationResponse from exc
