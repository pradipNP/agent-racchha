"""Intent resolution error types."""

from __future__ import annotations


class IntentResolutionError(Exception):
    """Base exception for intent resolver and provider failures."""


class GeminiProviderError(IntentResolutionError):
    """Raised when the Gemini intent provider fails."""


class GeminiConfigurationError(GeminiProviderError):
    """Raised when Gemini is not configured for use."""


class GeminiResponseError(GeminiProviderError):
    """Raised when Gemini returns invalid or unusable structured output."""
