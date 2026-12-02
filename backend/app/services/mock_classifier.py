class MockClassifier:
    """Return a fixed development fixture without analysing the image."""

    name = "mock"

    def classify(self, image_bytes: bytes, media_type: str) -> dict[str, str | bool]:
        return {
            "item": "Plastic beverage bottle",
            "category": "plastic",
            "explanation": "Mock classification result for development testing only.",
            "uncertain": False,
        }
