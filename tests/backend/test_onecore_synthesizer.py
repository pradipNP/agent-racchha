"""Tests for the OneCore WinRT synthesizer adapter."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.core.speech.onecore_synthesizer import OneCoreTtsError, WindowsOneCoreSynthesizer
from app.core.speech.tts_config import TtsConfig


def _mock_voice(display_name: str, language: str = "en-IN") -> MagicMock:
    voice = MagicMock()
    voice.display_name = display_name
    voice.language = language
    return voice


@patch("app.core.speech.onecore_synthesizer.run_coroutine_sync")
def test_onecore_synthesizer_delegates_to_async_runner(mock_run) -> None:
    synthesizer = WindowsOneCoreSynthesizer(TtsConfig(voice_preference="Hemant"))

    synthesizer.speak("Namaste Gurubhai.")

    mock_run.assert_called_once()


@patch("app.core.speech.onecore_synthesizer.run_coroutine_sync")
def test_onecore_synthesizer_ignores_empty_text(mock_run) -> None:
    synthesizer = WindowsOneCoreSynthesizer()

    synthesizer.speak("   ")

    mock_run.assert_not_called()


def test_onecore_apply_voice_selects_hemant_with_hi_in_language() -> None:
    hemant = _mock_voice("Microsoft Hemant", language="hi-IN")
    ravi = _mock_voice("Microsoft Ravi", language="en-IN")

    with patch.object(
        WindowsOneCoreSynthesizer,
        "_get_available_voices",
        return_value=[
            (ravi, ravi.display_name),
            (hemant, hemant.display_name),
        ],
    ):
        synth = MagicMock()
        synthesizer = WindowsOneCoreSynthesizer(TtsConfig(voice_preference="Hemant"))
        selected = synthesizer._apply_voice(synth)

    assert selected is hemant
    assert selected.language == "hi-IN"
    assert synth.voice is hemant


def test_onecore_apply_voice_still_supports_ravi_when_configured() -> None:
    ravi = _mock_voice("Microsoft Ravi", language="en-IN")
    heera = _mock_voice("Microsoft Heera", language="en-IN")

    with patch.object(
        WindowsOneCoreSynthesizer,
        "_get_available_voices",
        return_value=[(heera, heera.display_name), (ravi, ravi.display_name)],
    ):
        synth = MagicMock()
        synthesizer = WindowsOneCoreSynthesizer(TtsConfig(voice_preference="Ravi"))
        selected = synthesizer._apply_voice(synth)

    assert selected is ravi
    assert synth.voice is ravi


def test_onecore_apply_voice_raises_when_no_voices_installed() -> None:
    with patch.object(
        WindowsOneCoreSynthesizer,
        "_get_available_voices",
        return_value=[],
    ):
        synthesizer = WindowsOneCoreSynthesizer(TtsConfig(voice_preference="Hemant"))
        with pytest.raises(OneCoreTtsError, match="No OneCore speech voices"):
            synthesizer._apply_voice(MagicMock())


@patch("app.core.speech.onecore_synthesizer.run_coroutine_sync")
def test_onecore_apply_options_maps_rate_and_volume(mock_run) -> None:
    synthesizer = WindowsOneCoreSynthesizer(
        TtsConfig(rate_wpm=175, volume=0.88, enable_pauses=False)
    )
    synth = MagicMock()

    synthesizer._apply_options(synth)

    assert synth.options.speaking_rate == 0.88
    assert synth.options.audio_volume == 0.88


@patch("app.core.speech.onecore_synthesizer.run_coroutine_sync")
def test_onecore_synthesizer_requests_async_speak_path(mock_run) -> None:
    synthesizer = WindowsOneCoreSynthesizer(
        TtsConfig(voice_preference="Hemant", enable_pauses=True)
    )

    synthesizer.speak("Namaste, Gurubhai.")

    mock_run.assert_called_once()
