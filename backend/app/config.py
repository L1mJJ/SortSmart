import os
import re
import threading
from functools import lru_cache
from ipaddress import IPv4Address, IPv6Address
from pathlib import Path

from dotenv import dotenv_values

from .services.classification_service import ClassificationProvider, ClassifierUnavailable
from .services.gemini_classifier import GeminiClassifier
from .services.mock_classifier import MockClassifier


ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
_ORIGIN = re.compile(
    r"(https?)://(\[[a-f0-9:.]+\]|[a-z0-9.-]+)(?::([0-9]{1,5}))?",
    re.IGNORECASE | re.ASCII,
)
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")

_PROVIDER_LOCK = threading.Lock()
_CACHED_PROVIDER: ClassificationProvider | None = None
_CACHED_KEY: tuple[str, str] | None = None


@lru_cache(maxsize=1)
def _local_settings(path: Path) -> dict[str, str | None]:
    return dotenv_values(path, interpolate=False)


def _get_setting(name: str) -> str | None:
    if name in os.environ:
        return os.environ[name]
    return _local_settings(ENV_PATH).get(name)


def _normalize_origin(origin: str) -> str:
    match = _ORIGIN.fullmatch(origin)
    if match is None:
        raise ValueError

    scheme, host, port_text = match.groups()
    scheme = scheme.lower()
    host = host.lower()
    if host.startswith("["):
        host = f"[{IPv6Address(host[1:-1]).compressed}]"
    else:
        labels = host.removesuffix(".").split(".")
        if len(host.removesuffix(".")) > 253 or not all(_HOST_LABEL.fullmatch(label) for label in labels):
            raise ValueError
        if labels[-1].isdigit():
            host = str(IPv4Address(host.removesuffix(".")))

    if port_text is None:
        return f"{scheme}://{host}"
    port = int(port_text)
    if port > 65535:
        raise ValueError
    if port == (443 if scheme == "https" else 80):
        return f"{scheme}://{host}"
    return f"{scheme}://{host}:{port}"


def get_allowed_origins() -> list[str]:
    entries = (_get_setting("SORTSMART_ALLOWED_ORIGINS") or "").split(",")
    try:
        origins = [_normalize_origin(entry.strip()) for entry in entries if entry.strip()]
    except ValueError:
        raise ValueError(
            "Invalid SORTSMART_ALLOWED_ORIGINS. Use a comma-separated list of explicit "
            "HTTP or HTTPS origins with a host and optional port."
        ) from None
    return list(dict.fromkeys(origins))


def get_classification_provider() -> ClassificationProvider | None:
    global _CACHED_PROVIDER, _CACHED_KEY

    raw_name = _get_setting("SORTSMART_CLASSIFIER")
    provider_name = (raw_name if raw_name is not None else "mock").strip().lower()
    api_key = (_get_setting("GEMINI_API_KEY") or "").strip()
    cache_key = (provider_name, api_key)

    with _PROVIDER_LOCK:
        if _CACHED_PROVIDER is not None and _CACHED_KEY == cache_key:
            return _CACHED_PROVIDER

        if _CACHED_PROVIDER is not None and hasattr(_CACHED_PROVIDER, "close"):
            try:
                _CACHED_PROVIDER.close()
            except Exception:
                pass
            _CACHED_PROVIDER = None

        if provider_name == "mock":
            provider: ClassificationProvider = MockClassifier()
        elif provider_name == "gemini":
            if not api_key:
                raise ClassifierUnavailable("GEMINI_API_KEY is not configured")
            provider = GeminiClassifier(api_key=api_key)
        else:
            raise ClassifierUnavailable(f"Unsupported SORTSMART_CLASSIFIER: {provider_name}")

        _CACHED_PROVIDER = provider
        _CACHED_KEY = cache_key
        return _CACHED_PROVIDER


def close_classification_provider() -> None:
    global _CACHED_PROVIDER, _CACHED_KEY

    with _PROVIDER_LOCK:
        if _CACHED_PROVIDER is not None and hasattr(_CACHED_PROVIDER, "close"):
            try:
                _CACHED_PROVIDER.close()
            except Exception:
                pass
        _CACHED_PROVIDER = None
        _CACHED_KEY = None
