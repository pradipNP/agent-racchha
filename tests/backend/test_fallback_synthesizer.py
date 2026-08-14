"""Tests for the TTS fallback synthesizer wrapper."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.core.speech.fallback_synthesizer import FallbackTtsSynthesizer


def test_fallback_synthesizer_uses_primary_when_available() -> None:
    primary = MagicMock()
    fallback = MagicMock()
    synthesizer = FallbackTtsSynthesizer(primary=primary, fallback=fallback)

    synthesizer.speak("Hello Gurubhai.")

    primary.speak.assert_called_once_with("Hello Gurubhai.")
    fallback.speak.assert_not_called()


def test_fallback_synthesizer_uses_sapi_when_onecore_fails() -> None:
    primary = MagicMock()
    primary.speak.side_effect = RuntimeError("OneCore unavailable")
    fallback = MagicMock()
    synthesizer = FallbackTtsSynthesizer(primary=primary, fallback=fallback)

    synthesizer.speak("Namaste Gurubhai.")

    fallback.speak.assert_called_once_with("Namaste Gurubhai.")


def test_fallback_synthesizer_ignores_empty_text() -> None:
    primary = MagicMock()
    fallback = MagicMock()
    synthesizer = FallbackTtsSynthesizer(primary=primary, fallback=fallback)

    synthesizer.speak("   ")

    primary.speak.assert_not_called()
    fallback.speak.assert_not_called()
