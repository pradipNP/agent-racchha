"""Safe URL validation for browser navigation commands."""

from __future__ import annotations

from urllib.parse import urlparse


class UnsafeUrlError(ValueError):
    """Raised when a navigation URL is not allowed."""


def normalize_http_url(raw_url: str) -> str:
    """Validate and normalize an http/https URL for browser navigation."""
    candidate = raw_url.strip()
    if not candidate:
        raise UnsafeUrlError("URL cannot be empty.")

    parsed = urlparse(candidate)
    if not parsed.scheme:
        parsed = urlparse(f"https://{candidate}")

    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UnsafeUrlError(f"Unsupported URL scheme '{scheme}'.")

    if not parsed.netloc:
        raise UnsafeUrlError("URL must include a host.")

    if parsed.username or parsed.password:
        raise UnsafeUrlError("URLs with embedded credentials are not allowed.")

    normalized = parsed.geturl()
    return normalized
