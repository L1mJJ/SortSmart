from io import BytesIO
from struct import pack
from zlib import crc32

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.main import app


client = TestClient(app)


def make_image(image_format: str) -> bytes:
    with BytesIO() as buffer, Image.new("RGB", (2, 2)) as image:
        image.save(buffer, format=image_format)
        return buffer.getvalue()


@pytest.mark.parametrize("image_format, media_type", [
    ("JPEG", "image/jpeg"),
    ("PNG", "image/png"),
    ("WEBP", "image/webp"),
])
def test_supported_image_formats(monkeypatch, image_format: str, media_type: str):
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "mock")
    payload = make_image(image_format)
    response = client.post(
        "/api/classify", files={"image": ("upload.bin", payload, media_type)}
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.headers["X-SortSmart-Classifier"] == "mock"


@pytest.mark.parametrize("image_format, media_type", [
    ("JPEG", "application/octet-stream"),
    ("GIF", "image/gif"),
    ("GIF", "image/jpeg"),
    ("PNG", "image/jpeg"),
])
def test_unsupported_or_mismatched_media_type(image_format: str, media_type: str):
    response = client.post(
        "/api/classify", files={"image": ("upload.jpg", make_image(image_format), media_type)}
    )

    assert response.status_code == 415


def test_text_disguised_as_jpeg():
    response = client.post(
        "/api/classify", files={"image": ("upload.jpg", b"plain text", "image/jpeg")}
    )

    assert response.status_code == 400


def test_truncated_jpeg():
    response = client.post(
        "/api/classify", files={"image": ("upload.jpg", make_image("JPEG")[:-2], "image/jpeg")}
    )

    assert response.status_code == 400


def test_excessive_dimensions():
    payload = make_image("PNG")
    # Replace the IHDR dimensions and checksum without allocating a large image.
    header = b"IHDR" + pack(">II", 5_001, 5_000) + payload[24:29]
    payload = payload[:12] + header + pack(">I", crc32(header)) + payload[33:]
    response = client.post(
        "/api/classify", files={"image": ("upload.png", payload, "image/png")}
    )

    assert response.status_code == 400
    assert "25,000,000 pixels" in response.json()["detail"]


@pytest.mark.filterwarnings("error::PIL.Image.DecompressionBombWarning")
@pytest.mark.parametrize("pixel_threshold", [3, 1])
def test_decompression_bomb_protection(monkeypatch, pixel_threshold: int):
    payload = make_image("PNG")
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", pixel_threshold)
    response = client.post(
        "/api/classify", files={"image": ("upload.png", payload, "image/png")}
    )

    assert response.status_code == 400
    assert "pixel limit" in response.json()["detail"]
