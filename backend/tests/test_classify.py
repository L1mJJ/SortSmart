from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from backend.app.main import app


client = TestClient(app)


def test_submit_image():
    with BytesIO() as buffer, Image.new("RGB", (2, 2)) as image:
        image.save(buffer, format="JPEG")
        payload = buffer.getvalue()

    response = client.post(
        "/api/classify", files={"image": ("plastic_bottle.jpg", payload, "image/jpeg")}
    )

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "message": "Image received successfully",
        "filename": "plastic_bottle.jpg",
        "content_type": "image/jpeg",
        "size": len(payload),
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
