"""Tests for the text-to-speech service."""

from unittest.mock import MagicMock, call

from app.services.tts_service import TTSService


def test_tts_service_speaks_normalized_text() -> None:
    synthesizer = MagicMock()
    service = TTSService(synthesizer=synthesizer)

    service.speak("  Hello there.  ")

    synthesizer.speak.assert_called_once_with("Hello there.")


def test_tts_service_ignores_empty_text() -> None:
    synthesizer = MagicMock()
    service = TTSService(synthesizer=synthesizer)

    service.speak("   ")

    synthesizer.speak.assert_not_called()


def test_tts_service_does_not_propagate_synthesizer_errors() -> None:
    synthesizer = MagicMock()
    synthesizer.speak.side_effect = RuntimeError("SAPI unavailable")
    service = TTSService(synthesizer=synthesizer)

    service.speak("Hello")


def test_tts_service_speak_many_preserves_order() -> None:
    synthesizer = MagicMock()
    service = TTSService(synthesizer=synthesizer)

    service.speak_many(["First", "Second"])

    assert synthesizer.speak.call_args_list == [call("First"), call("Second")]
