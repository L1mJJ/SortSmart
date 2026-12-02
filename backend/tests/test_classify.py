from io import BytesIO
from tempfile import SpooledTemporaryFile
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from PIL.PngImagePlugin import PngInfo
from starlette import formparsers

from backend.app import config
from backend.app.main import app


client = TestClient(app)


def test_submit_image(monkeypatch):
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "mock")
    with BytesIO() as buffer, Image.new("RGB", (2, 2)) as image:
        image.save(buffer, format="JPEG")
        payload = buffer.getvalue()

    response = client.post(
        "/api/classify", files={"image": ("unrelated-name.jpg", payload, "image/jpeg")}
    )

    assert response.status_code == 200
    assert response.headers["X-SortSmart-Classifier"] == "mock"
    assert response.json() == {
        "success": True,
        "result": {
            "item": "Plastic beverage bottle",
            "category": "plastic",
            "explanation": "Mock classification result for development testing only.",
            "uncertain": False,
        },
        "guidance": {
            "preparation": [
                "Empty the container.",
                "Remove residue, then clean and dry the container where appropriate.",
            ],
            "disposal": "Confirm that your local recycling collector accepts the plastic type and item before putting it out or dropping it off.",
        },
    }


def test_missing_image():
    response = client.post(
        "/api/classify", files={"other": ("example.jpg", b"data", "image/jpeg")}
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "image"]


def test_empty_image():
    response = client.post(
        "/api/classify", files={"image": ("empty.jpg", b"", "image/jpeg")}
    )

    assert response.status_code == 400


def test_oversized_upload():
    response = client.post(
        "/api/classify", files={"image": ("upload.jpg", b"x" * 5_242_881, "image/jpeg")}
    )

    assert response.status_code == 413


def png_with_text(text):
    metadata = PngInfo()
    metadata.add_text("padding", text)
    with BytesIO() as buffer, Image.new("RGB", (2, 2)) as image:
        image.save(buffer, format="PNG", pnginfo=metadata)
        return buffer.getvalue()


@pytest.mark.parametrize(("extra_bytes", "expected_status"), [(0, 200), (1, 413)])
def test_valid_image_at_upload_boundary(monkeypatch, extra_bytes, expected_status):
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "mock")
    target_size = 5 * 1024 * 1024 + extra_bytes
    # Size the PNG with a valid uncompressed text chunk.
    payload = png_with_text("x" * (target_size - len(png_with_text(""))))
    assert len(payload) == target_size
    with Image.open(BytesIO(payload)) as image:
        image.load()

    response = client.post("/api/classify", files={"image": ("test.png", payload, "image/png")})

    assert response.status_code == expected_status


@pytest.mark.parametrize(("read_fails", "invalid_image", "close_fails", "expected_status", "detail"), [
    (True, False, False, 500, "Unable to read the uploaded image"),
    (True, False, True, 500, "Unable to read the uploaded image"),
    (False, True, False, 400, "Uploaded file contains invalid or corrupted image data"),
    (False, True, True, 400, "Uploaded file contains invalid or corrupted image data"),
    (False, False, True, 500, "Unable to close the uploaded image"),
])
def test_upload_resource_failures(monkeypatch, read_fails, invalid_image, close_fails, expected_status, detail):
    events = []

    class TestUploadFile(SpooledTemporaryFile):
        def read(self, size=-1):
            events.append("read")
            if read_fails:
                raise OSError("private storage path")
            return super().read(size)

        def close(self):
            if self.closed:
                return
            super().close()
            events.append("close")
            if close_fails:
                raise OSError("private cleanup details")

    monkeypatch.setattr(formparsers, "SpooledTemporaryFile", TestUploadFile)
    get_provider = Mock()
    monkeypatch.setattr(config, "get_classification_provider", get_provider)
    payload = b"invalid image" if invalid_image else png_with_text("")

    response = client.post("/api/classify", files={"image": ("test.png", payload, "image/png")})

    assert response.status_code == expected_status
    assert response.json() == {"detail": detail}
    assert events == ["read", "close"]
    get_provider.assert_not_called()
