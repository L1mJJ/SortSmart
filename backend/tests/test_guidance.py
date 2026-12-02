import json
import re
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.main import app
from backend.app.services import guidance_service


client = TestClient(app)


@pytest.mark.parametrize("category", ["plastic", "paper", "cardboard", "glass", "metal", "general_waste"])
def test_guidance_for_supported_category(category):
    stored = json.loads(guidance_service.GUIDANCE_PATH.read_text(encoding="utf-8"))[category]
    guidance = guidance_service.get_guidance(category)

    assert guidance.model_dump() == {
        "preparation": stored["preparation"],
        "disposal": stored["disposal"],
    }
    assert guidance.preparation
    assert all(instruction.strip() for instruction in guidance.preparation)
    assert guidance.disposal.strip()
    assert stored["local_acceptance"].strip()
    assert re.search(
        r"https://(?:www\.selkitar\.com\.my|www\.ipc\.com\.my|(?:ewaste|www)\.doe\.gov\.my)/[^\s]+",
        stored["source"],
    )


def test_general_guidance_advises_verification():
    guidance = guidance_service.get_guidance("general_waste")

    assert any("verify the material" in instruction for instruction in guidance.preparation)
    assert "Consult an appropriate local disposal provider" in guidance.disposal
    assert "registered or authorized household e-waste collector" in guidance.disposal
    assert "dedicated collection service" in guidance.disposal


def test_glass_guidance_distinguishes_provider_acceptance():
    guidance = guidance_service.get_guidance("glass")

    assert "IPC accepts certain food and beverage glass bottles and jars" in guidance.disposal
    assert "SELKitar excludes glass" in guidance.disposal
    assert "mirrors, ceramics and cookware" in guidance.disposal


@pytest.mark.parametrize("problem", [
    "missing file",
    "malformed JSON",
    "missing category",
    "empty instructions",
    "invalid instruction",
    "empty disposal",
    "missing source",
    "invalid local acceptance",
])
def test_invalid_database_returns_server_error(monkeypatch, tmp_path, problem):
    path = tmp_path / "invalid_guidance.json"
    database = json.loads(guidance_service.GUIDANCE_PATH.read_text(encoding="utf-8"))
    match problem:
        case "missing category":
            del database["paper"]
        case "empty instructions":
            database["plastic"]["preparation"] = []
        case "invalid instruction":
            database["plastic"]["preparation"] = [123]
        case "empty disposal":
            database["plastic"]["disposal"] = " "
        case "missing source":
            del database["plastic"]["source"]
        case "invalid local acceptance":
            database["plastic"]["local_acceptance"] = False

    if problem != "missing file":
        path.write_text("{" if problem == "malformed JSON" else json.dumps(database), encoding="utf-8")
    monkeypatch.setattr(guidance_service, "GUIDANCE_PATH", path)
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "mock")

    with pytest.raises(guidance_service.GuidanceUnavailable):
        guidance_service.get_guidance("plastic")

    with BytesIO() as buffer, Image.new("RGB", (2, 2)) as image:
        image.save(buffer, format="PNG")
        response = client.post(
            "/api/classify", files={"image": ("test.png", buffer.getvalue(), "image/png")}
        )

    assert response.status_code == 500
    assert response.json() == {"detail": "Recycling guidance is unavailable"}
