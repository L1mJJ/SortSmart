import pytest
from fastapi.testclient import TestClient

from backend.app import config


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    monkeypatch.delenv("SORTSMART_CLASSIFIER", raising=False)
    monkeypatch.delenv("SORTSMART_ALLOWED_ORIGINS", raising=False)
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / ".env")


@pytest.fixture
def app_factory(isolated_settings):
    from backend.app.main import create_app

    return create_app


@pytest.fixture
def client(app_factory):
    return TestClient(app_factory())
