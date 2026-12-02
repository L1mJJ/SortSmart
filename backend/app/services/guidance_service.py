from functools import lru_cache
from pathlib import Path
from typing import get_args

from pydantic import TypeAdapter, ValidationError

from ..schemas import MaterialCategory, RecyclingGuidance, StoredRecyclingGuidance


GUIDANCE_PATH = Path(__file__).resolve().parents[2] / "data" / "recycling_guidance.json"
guidance_adapter = TypeAdapter(dict[MaterialCategory, StoredRecyclingGuidance])


class GuidanceUnavailable(Exception):
    """The local guidance database could not be loaded or validated."""


@lru_cache(maxsize=1)
def _load_guidance(path: Path) -> dict[MaterialCategory, StoredRecyclingGuidance]:
    try:
        database = guidance_adapter.validate_json(path.read_bytes())
    except (OSError, ValidationError) as exc:
        raise GuidanceUnavailable("Unable to load or validate recycling guidance") from exc

    if database.keys() != set(get_args(MaterialCategory)):
        raise GuidanceUnavailable("Recycling guidance is missing one or more supported categories")
    return database


def get_guidance(category: MaterialCategory) -> RecyclingGuidance:
    entry = _load_guidance(GUIDANCE_PATH).get(category)
    if entry is None:
        raise GuidanceUnavailable("Recycling guidance is missing for the requested category")
    return RecyclingGuidance(preparation=entry.preparation, disposal=entry.disposal)
