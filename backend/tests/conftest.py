from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend.app import config


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    monkeypatch.delenv("SORTSMART_CLASSIFIER", raising=False)
    monkeypatch.delenv("SORTSMART_ALLOWED_ORIGINS", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / ".env")
    config._local_settings.cache_clear()
    config.close_classification_provider()
    yield
    config.close_classification_provider()
    config._local_settings.cache_clear()


@pytest.fixture
def gemini_client(monkeypatch):
    from backend.app.services import gemini_classifier

    client = Mock()
    monkeypatch.setattr(gemini_classifier.genai, "Client", Mock(return_value=client))
    return client


@pytest.fixture
def app_factory(isolated_settings):
    from backend.app.main import create_app

    return create_app


@pytest.fixture
def client(app_factory):
    return TestClient(app_factory())
