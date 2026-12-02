import os
import re
from functools import lru_cache
from ipaddress import IPv4Address, IPv6Address
from pathlib import Path

from dotenv import dotenv_values

from .services.classification_service import ClassificationProvider
from .services.mock_classifier import MockClassifier


ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
_ORIGIN = re.compile(
    r"(https?)://(\[[a-f0-9:.]+\]|[a-z0-9.-]+)(?::([0-9]{1,5}))?",
    re.IGNORECASE | re.ASCII,
)
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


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
    if _get_setting("SORTSMART_CLASSIFIER") == "mock":
        return MockClassifier()
    return None
