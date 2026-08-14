"""Tests for the Windows SAPI synthesizer adapter."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.core.speech.synthesizer import WindowsSapiSynthesizer
from app.core.speech.tts_config import TtsConfig


def _mock_voice(description: str) -> MagicMock:
    voice = MagicMock()
    voice.GetDescription.return_value = description
    return voice


def _mock_speaker(*descriptions: str) -> MagicMock:
    speaker = MagicMock()
    voice_objects = [_mock_voice(description) for description in descriptions]
    voices = MagicMock()
    voices.Count = len(voice_objects)
    voices.Item.side_effect = voice_objects
    speaker.GetVoices.return_value = voices
    speaker.Voice = voice_objects[0]
    speaker.voice_objects = voice_objects
    return speaker


@patch("win32com.client.Dispatch")
def test_synthesizer_selects_madhur_when_available(mock_dispatch) -> None:
    speaker = _mock_speaker(
        "Microsoft David Desktop - English (United States)",
        "Microsoft Madhur - Hindi (India)",
        "Microsoft Zira Desktop - English (United States)",
    )
    madhur_voice = speaker.voice_objects[1]
    mock_dispatch.return_value = speaker

    synthesizer = WindowsSapiSynthesizer(
        TtsConfig(voice_preference="Madhur", rate_wpm=140, enable_pauses=True)
    )
    synthesizer.speak("Namaste Racchha Gurubhai, aap kaise hain?")

    assert speaker.Voice is madhur_voice
    assert speaker.Rate <= 0
    assert speaker.Speak.call_args[0][1] == 8


@patch("win32com.client.Dispatch")
def test_synthesizer_falls_back_when_madhur_unavailable(mock_dispatch) -> None:
    speaker = _mock_speaker(
        "Microsoft David Desktop - English (United States)",
        "Microsoft Zira Desktop - English (United States)",
    )
    zira_voice = speaker.voice_objects[1]
    mock_dispatch.return_value = speaker

    synthesizer = WindowsSapiSynthesizer(
        TtsConfig(voice_preference="Madhur", rate_wpm=140, enable_pauses=True)
    )
    synthesizer.speak("Namaste Racchha Gurubhai, aap kaise hain?")

    assert speaker.Voice is zira_voice


@patch("win32com.client.Dispatch")
def test_synthesizer_applies_zira_voice_slower_rate_and_pauses(mock_dispatch) -> None:
    speaker = _mock_speaker(
        "Microsoft David Desktop - English (United States)",
        "Microsoft Zira Desktop - English (United States)",
    )
    zira_voice = speaker.voice_objects[1]
    mock_dispatch.return_value = speaker

    synthesizer = WindowsSapiSynthesizer(
        TtsConfig(rate_wpm=140, volume=0.88, enable_pauses=True)
    )
    synthesizer.speak("Namaste, Gurubhai. Kya haal hai?")

    assert speaker.Voice is zira_voice
    assert speaker.Rate <= 0
    assert speaker.Volume == 88
    spoken_text = speaker.Speak.call_args[0][0]
    assert spoken_text.startswith("<speak>")
    assert '<break time="280ms"/>' in spoken_text
    assert speaker.Speak.call_args[0][1] == 8


@patch("win32com.client.Dispatch")
def test_synthesizer_honors_explicit_voice_preference(mock_dispatch) -> None:
    speaker = _mock_speaker(
        "Microsoft David Desktop - English (United States)",
        "Microsoft Zira Desktop - English (United States)",
    )
    david_voice = speaker.voice_objects[0]
    mock_dispatch.return_value = speaker

    synthesizer = WindowsSapiSynthesizer(
        TtsConfig(voice_preference="David", enable_pauses=False)
    )
    synthesizer.speak("Hello there.")

    assert speaker.Voice is david_voice
    assert speaker.Speak.call_args[0][0] == "Hello there."
    assert speaker.Speak.call_args[0][1] == 0


@patch("win32com.client.Dispatch")
def test_synthesizer_ignores_empty_text(mock_dispatch) -> None:
    synthesizer = WindowsSapiSynthesizer()

    synthesizer.speak("   ")

    mock_dispatch.assert_not_called()
