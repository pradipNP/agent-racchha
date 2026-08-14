"""Tests for Windows SAPI TTS configuration helpers."""

from __future__ import annotations

from app.core.speech.tts_config import (
    prepare_speech_text,
    prepare_winrt_ssml,
    resolve_voice_selection,
    select_voice_description,
    wpm_to_sapi_rate,
    wpm_to_speaking_rate,
)


def test_wpm_to_speaking_rate_maps_conversational_default() -> None:
    assert wpm_to_speaking_rate(200) == 1.0
    assert wpm_to_speaking_rate(175) == 0.88
    assert wpm_to_speaking_rate(165) == 0.82
    assert wpm_to_speaking_rate(180) == 0.9
    assert wpm_to_speaking_rate(140) == 0.7
    assert wpm_to_speaking_rate(140) < wpm_to_speaking_rate(175) < wpm_to_speaking_rate(200)


def test_prepare_winrt_ssml_adds_ssml_breaks() -> None:
    result = prepare_winrt_ssml("Namaste, Gurubhai. Kya haal hai?", language="en-IN")

    assert result.startswith(
        "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-IN'>"
    )
    assert '<break time="280ms"/>' in result
    assert '<break time="450ms"/>' in result
    assert "Namaste" in result


def test_select_voice_prefers_hemant_when_available() -> None:
    voices = [
        "Microsoft David - English (United States)",
        "Microsoft Ravi - English (India)",
        "Microsoft Hemant - Hindi (India)",
    ]

    selected = select_voice_description(voices, voice_preference="Hemant")

    assert selected == "Microsoft Hemant - Hindi (India)"


def test_select_voice_prefers_madhur_when_available() -> None:
    voices = [
        "Microsoft David Desktop - English (United States)",
        "Microsoft Zira Desktop - English (United States)",
        "Microsoft Madhur - Hindi (India)",
    ]

    selected = select_voice_description(voices, voice_preference="Madhur")

    assert selected == "Microsoft Madhur - Hindi (India)"


def test_select_voice_falls_back_when_madhur_unavailable() -> None:
    voices = [
        "Microsoft David Desktop - English (United States)",
        "Microsoft Zira Desktop - English (United States)",
    ]

    selection = resolve_voice_selection(voices, voice_preference="Madhur")

    assert selection.preference_matched is False
    assert selection.description == "Microsoft Zira Desktop - English (United States)"


def test_select_voice_prefers_hindi_or_indian_voice_when_available() -> None:
    voices = [
        "Microsoft David Desktop - English (United States)",
        "Microsoft Zira Desktop - English (United States)",
        "Microsoft Heera - English (India)",
    ]

    selected = select_voice_description(voices)

    assert selected == "Microsoft Heera - English (India)"


def test_select_voice_prefers_hemant_in_default_preference_chain() -> None:
    voices = [
        "Microsoft David - English (United States)",
        "Microsoft Hemant - Hindi (India)",
        "Microsoft Ravi - English (India)",
    ]

    selected = select_voice_description(voices)

    assert selected == "Microsoft Hemant - Hindi (India)"


def test_select_voice_prefers_madhur_in_default_preference_chain() -> None:
    voices = [
        "Microsoft David Desktop - English (United States)",
        "Microsoft Madhur - Hindi (India)",
        "Microsoft Zira Desktop - English (United States)",
    ]

    selected = select_voice_description(voices)

    assert selected == "Microsoft Madhur - Hindi (India)"


def test_select_voice_honors_explicit_preference() -> None:
    voices = [
        "Microsoft David Desktop - English (United States)",
        "Microsoft Zira Desktop - English (United States)",
    ]

    selected = select_voice_description(voices, voice_preference="Zira")

    assert selected == "Microsoft Zira Desktop - English (United States)"


def test_select_voice_falls_back_to_zira_for_hinglish() -> None:
    voices = [
        "Microsoft David Desktop - English (United States)",
        "Microsoft Zira Desktop - English (United States)",
    ]

    selected = select_voice_description(voices)

    assert selected == "Microsoft Zira Desktop - English (United States)"


def test_wpm_to_sapi_rate_is_slower_than_default() -> None:
    assert wpm_to_sapi_rate(200) >= wpm_to_sapi_rate(140)


def test_prepare_speech_text_adds_clause_and_sentence_pauses() -> None:
    result = prepare_speech_text("Namaste, Gurubhai. Kya haal hai?")

    assert result.startswith("<speak>")
    assert result.endswith("</speak>")
    assert '<break time="280ms"/>' in result
    assert '<break time="450ms"/>' in result
    assert "Namaste" in result
    assert "Kya haal hai" in result


def test_prepare_speech_text_without_pauses_returns_plain_text() -> None:
    text = "Hello Raksha, open notepad."

    assert prepare_speech_text(text, enable_pauses=False) == text
