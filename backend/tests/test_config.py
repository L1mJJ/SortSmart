import pytest

from backend.app import config
from backend.app.services.gemini_classifier import GeminiClassifier
from backend.app.services.mock_classifier import MockClassifier


def test_default_configuration():
    assert config.get_allowed_origins() == []
    assert config.get_classification_provider() is None


@pytest.mark.parametrize(
    ("setting", "expected"),
    [
        ("http://localhost:5173", ["http://localhost:5173"]),
        (
            "http://127.0.0.1:8080,https://frontend.example",
            ["http://127.0.0.1:8080", "https://frontend.example"],
        ),
        (" ,  https://frontend.example  , , ", ["https://frontend.example"]),
        (" , , ", []),
        ("https://frontend.example,HTTPS://FRONTEND.EXAMPLE:443", ["https://frontend.example"]),
        ("http://[0:0:0:0:0:0:0:1]:8080", ["http://[::1]:8080"]),
    ],
)
def test_allowed_origins(monkeypatch, setting, expected):
    monkeypatch.setenv("SORTSMART_ALLOWED_ORIGINS", setting)
    assert config.get_allowed_origins() == expected


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://*.example",
        "null",
        "ftp://frontend.example",
        "frontend.example",
        "https://",
        "https://two words.example",
        "https://frontend.example/",
        "https://frontend.example/path",
        "https://frontend.example?",
        "https://frontend.example#",
        "https://frontend.example?query=secret",
        "https://frontend.example#fragment",
        "https://user:secret@frontend.example",
        "https://frontend.example:",
        "https://frontend.example:99999",
        "https://bad-.example",
        "http://[::bad::]",
        "http://999.0.0.1",
    ],
)
def test_invalid_origin_is_rejected_without_echoing_configuration(app_factory, monkeypatch, origin):
    monkeypatch.setenv("SORTSMART_ALLOWED_ORIGINS", f"https://valid.example,{origin}")

    with pytest.raises(ValueError, match="^Invalid SORTSMART_ALLOWED_ORIGINS") as error:
        app_factory()

    assert origin not in str(error.value)


def test_dotenv_fallback_and_process_precedence(monkeypatch):
    config.ENV_PATH.write_text(
        "SORTSMART_CLASSIFIER=mock\nSORTSMART_ALLOWED_ORIGINS=https://file.example\n",
        encoding="utf-8",
    )

    assert isinstance(config.get_classification_provider(), MockClassifier)
    assert config.get_allowed_origins() == ["https://file.example"]
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "")
    monkeypatch.setenv("SORTSMART_ALLOWED_ORIGINS", "https://process.example")
    assert config.get_classification_provider() is None
    assert config.get_allowed_origins() == ["https://process.example"]
    monkeypatch.setenv("SORTSMART_ALLOWED_ORIGINS", "")
    assert config.get_allowed_origins() == []


def test_gemini_provider_selected_when_api_key_present(monkeypatch):
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "  GEMINI  ")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")

    provider = config.get_classification_provider()

    assert isinstance(provider, GeminiClassifier)
    assert provider.name == "gemini"


@pytest.mark.parametrize("api_key", [None, "", "   "])
def test_gemini_provider_without_api_key_returns_none(monkeypatch, api_key):
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "gemini")
    if api_key is not None:
        monkeypatch.setenv("GEMINI_API_KEY", api_key)

    assert config.get_classification_provider() is None


def test_provider_cache_tracks_configuration(monkeypatch, gemini_client):
    config.ENV_PATH.write_text("GEMINI_API_KEY=test-file-key\n", encoding="utf-8")
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "gemini")
    first = config.get_classification_provider()
    assert isinstance(first, GeminiClassifier)
    assert config.get_classification_provider() is first
    first._get_client()

    monkeypatch.setenv("GEMINI_API_KEY", "test-process-key")
    second = config.get_classification_provider()
    assert isinstance(second, GeminiClassifier)
    assert second is not first
    gemini_client.close.assert_called_once()
    second._get_client()

    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert config.get_classification_provider() is None
    assert gemini_client.close.call_count == 2

    monkeypatch.setenv("SORTSMART_CLASSIFIER", "mock")
    mock = config.get_classification_provider()
    assert isinstance(mock, MockClassifier)
    monkeypatch.setenv("GEMINI_API_KEY", "unused-test-key")
    assert config.get_classification_provider() is mock
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "unsupported")
    assert config.get_classification_provider() is None
    monkeypatch.setenv("SORTSMART_CLASSIFIER", "mock")
    assert config.get_classification_provider() is not mock
