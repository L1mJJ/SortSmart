import pytest

from backend.app import config
from backend.app.services.mock_classifier import MockClassifier


def test_default_configuration():
    assert config.get_allowed_origins() == []
    assert config.get_classification_provider() is None


@pytest.mark.parametrize(
    ("setting", "expected"),
    [
        ("http://localhost:5173", ["http://localhost:5173"]),
        ("http://127.0.0.1:8080,https://frontend.example", ["http://127.0.0.1:8080", "https://frontend.example"]),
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
        "*", "https://*.example", "null", "ftp://frontend.example",
        "frontend.example", "https://", "https://two words.example",
        "https://frontend.example/", "https://frontend.example/path",
        "https://frontend.example?", "https://frontend.example#",
        "https://frontend.example?query=secret", "https://frontend.example#fragment",
        "https://user:secret@frontend.example", "https://frontend.example:",
        "https://frontend.example:99999", "https://bad-.example",
        "http://[::bad::]", "http://999.0.0.1",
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
