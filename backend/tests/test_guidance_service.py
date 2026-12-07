import json

import pytest

from backend.app import guidance_service
from backend.app.schemas import MaterialCategory, RecyclingGuidance, StoredRecyclingGuidance


@pytest.fixture(autouse=True)
def clear_guidance_cache():
    guidance_service._cached_catalog.cache_clear()
    yield
    guidance_service._cached_catalog.cache_clear()


@pytest.mark.parametrize(
    "category",
    ["plastic", "paper", "cardboard", "glass", "metal", "general_waste"],
)
def test_all_categories_load_and_return_public_guidance(category: MaterialCategory):
    stored = guidance_service.get_stored_guidance(category)
    assert isinstance(stored, StoredRecyclingGuidance)
    assert stored.preparation
    assert stored.disposal
    assert stored.local_acceptance
    assert stored.source

    public = guidance_service.get_guidance(category)
    assert isinstance(public, RecyclingGuidance)
    assert public.model_dump() == {
        "preparation": stored.preparation,
        "disposal": stored.disposal,
    }
    assert "local_acceptance" not in public.model_dump()
    assert "source" not in public.model_dump()


def test_missing_category_raises_guidance_error(tmp_path):
    data = json.loads(guidance_service.GUIDANCE_PATH.read_text(encoding="utf-8"))
    del data["glass"]
    bad_file = tmp_path / "recycling_guidance.json"
    bad_file.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(guidance_service.GuidanceUnavailableError):
        guidance_service.load_guidance_catalog(bad_file)


def test_invalid_json_raises_guidance_error(tmp_path):
    bad_file = tmp_path / "recycling_guidance.json"
    bad_file.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(guidance_service.GuidanceUnavailableError):
        guidance_service.load_guidance_catalog(bad_file)


def test_empty_preparation_list_raises_guidance_error(tmp_path):
    data = json.loads(guidance_service.GUIDANCE_PATH.read_text(encoding="utf-8"))
    data["paper"]["preparation"] = []
    bad_file = tmp_path / "recycling_guidance.json"
    bad_file.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(guidance_service.GuidanceUnavailableError):
        guidance_service.load_guidance_catalog(bad_file)
