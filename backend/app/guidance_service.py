from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from typing import get_args

from pydantic import ValidationError

from backend.app.schemas import (
    MaterialCategory,
    RecyclingGuidance,
    StoredRecyclingGuidance,
)

GUIDANCE_PATH = Path(__file__).resolve().parents[1] / "data" / "recycling_guidance.json"
ALL_CATEGORIES: tuple[MaterialCategory, ...] = get_args(MaterialCategory)


class GuidanceUnavailableError(RuntimeError):
    pass


def load_guidance_catalog(path: Path = GUIDANCE_PATH) -> dict[MaterialCategory, StoredRecyclingGuidance]:
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GuidanceUnavailableError("Unable to load recycling guidance data.") from exc

    if not isinstance(data, dict):
        raise GuidanceUnavailableError("Recycling guidance data must be a JSON object.")

    missing = [category for category in ALL_CATEGORIES if category not in data]
    if missing:
        raise GuidanceUnavailableError(f"Missing recycling guidance for categories: {', '.join(missing)}")

    catalog: dict[MaterialCategory, StoredRecyclingGuidance] = {}
    for category in ALL_CATEGORIES:
        try:
            catalog[category] = StoredRecyclingGuidance.model_validate(data[category])
        except ValidationError as exc:
            raise GuidanceUnavailableError(f"Invalid guidance entry for category '{category}'.") from exc

    return catalog


@lru_cache(maxsize=1)
def _cached_catalog(path: Path) -> dict[MaterialCategory, StoredRecyclingGuidance]:
    return load_guidance_catalog(path)


def get_stored_guidance(
    category: MaterialCategory,
    path: Path = GUIDANCE_PATH,
) -> StoredRecyclingGuidance:
    catalog = _cached_catalog(path)
    try:
        return catalog[category]
    except KeyError as exc:
        raise GuidanceUnavailableError(f"Unsupported guidance category '{category}'.") from exc


def get_guidance(
    category: MaterialCategory,
    path: Path = GUIDANCE_PATH,
) -> RecyclingGuidance:
    stored = get_stored_guidance(category, path=path)
    return RecyclingGuidance(
        preparation=stored.preparation,
        disposal=stored.disposal,
    )
