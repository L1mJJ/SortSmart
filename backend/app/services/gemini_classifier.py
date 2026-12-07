from __future__ import annotations

import json
import threading
from typing import Any

from google import genai
from google.genai import types
from pydantic import ValidationError

from ..schemas import ClassificationResult
from .classification_service import (
    ClassifierUnavailable,
    InvalidClassificationResponse,
)

ALLOWED_CATEGORIES = (
    "plastic",
    "paper",
    "glass",
    "metal",
    "e_waste",
    "general_waste",
)

SYSTEM_PROMPT = (
    "You classify waste items from images for recycling guidance. "
    "Return JSON matching the schema with non-empty 'item' and 'explanation', "
    "'category' strictly from the six allowed identifiers, and boolean 'uncertain'. "
    "Set 'uncertain' to true if the image is blurry, obstructed, or ambiguous."
)


class GeminiClassifier:
    name = "gemini"

    def __init__(
        self,
        api_key: str | None,
        model: str = "gemini-2.5-flash",
        timeout_seconds: float = 15.0,
        max_retries: int = 1,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._max_retries = max(0, max_retries)
        self._lock = threading.Lock()
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if not self._api_key:
            raise ClassifierUnavailable("GEMINI_API_KEY is not configured")
        with self._lock:
            if self._client is None:
                try:
                    http_options = types.HttpOptions(
                        timeout=int(self._timeout_seconds * 1000)
                    )
                    self._client = genai.Client(
                        api_key=self._api_key,
                        http_options=http_options,
                    )
                except Exception as exc:
                    raise ClassifierUnavailable("Failed to initialize Gemini client") from exc
            return self._client

    def close(self) -> None:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.close()
                finally:
                    self._client = None

    def classify(self, image_bytes: bytes, media_type: str) -> ClassificationResult:
        client = self._get_client()
        contents = [
            types.Part.from_bytes(data=image_bytes, mime_type=media_type),
            "Classify this item and set uncertain=true if ambiguous.",
        ]
        gen_config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=ClassificationResult,
            temperature=0.0,
        )

        last_exc: Exception | None = None
        for _ in range(self._max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=self._model,
                    contents=contents,
                    config=gen_config,
                )
                last_exc = None
                break
            except (ClassifierUnavailable, InvalidClassificationResponse):
                raise
            except Exception as exc:
                last_exc = exc

        if last_exc is not None:
            raise ClassifierUnavailable("Gemini classification request failed") from last_exc

        raw_text = getattr(response, "text", None)
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise InvalidClassificationResponse("Empty response from Gemini")

        try:
            payload: Any = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise InvalidClassificationResponse("Malformed JSON from Gemini") from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("uncertain"), bool):
            raise InvalidClassificationResponse("Invalid candidate fields from Gemini")

        if payload.get("category") not in ALLOWED_CATEGORIES:
            raise InvalidClassificationResponse("Invalid category from Gemini")

        try:
            return ClassificationResult.model_validate(payload)
        except ValidationError as exc:
            raise InvalidClassificationResponse("Schema validation failed") from exc
