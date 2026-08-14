"""Tests for speech-only pronunciation normalization."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.core.speech.fallback_synthesizer import FallbackTtsSynthesizer
from app.core.speech.speech_text_normalizer import (
    prepare_speech_text,
    prepare_speech_text_detailed,
)


def test_bilkul_gurubhai_notepad_sentence() -> None:
    original = "Bilkul Gurubhai, abhi Notepad khol raha hoon!"
    assert prepare_speech_text(original) == (
        "बिल्कुल गुरुभाई, अभी नोटपैड खोल रहा हूँ!"
    )


def test_hello_gurubhai_kya_haal_hai() -> None:
    original = "hello Gurubhai kya haal hai"
    assert prepare_speech_text(original) == "हेलो गुरुभाई क्या हाल है"


def test_racchha_gurubhai_chrome_youtube_sentence() -> None:
    original = "Racchha Gurubhai, Chrome kholo aur YouTube search karo."
    assert prepare_speech_text(original) == (
        "रच्छा गुरुभाई, क्रोम खोलो और यूट्यूब सर्च करो."
    )


def test_python_kya_hota_hai() -> None:
    original = "Python kya hota hai?"
    assert prepare_speech_text(original) == "पाइथन क्या होता है?"


def test_racchha_ai_computer_control_sentence() -> None:
    original = "Racchha AI, aaj hum apna computer control system bana rahe hain."
    assert prepare_speech_text(original) == (
        "रच्छा एआई, आज हम अपना कंप्यूटर कंट्रोल सिस्टम बना रहे हैं."
    )


def test_genuine_english_sentence_unchanged() -> None:
    text = "Open Chrome and search Google."
    assert prepare_speech_text(text) == text


def test_url_unchanged() -> None:
    text = "https://google.com"
    assert prepare_speech_text(text) == text


def test_windows_path_unchanged() -> None:
    text = r"D:\Web_Projects\Racchha\backend"
    assert prepare_speech_text(text) == text


def test_numbers_and_version_preserved_in_hinglish() -> None:
    original = "Python 3.12 Windows 11 par chal raha hai."
    assert prepare_speech_text(original) == (
        "पाइथन 3.12 विंडोज़ 11 पर चल रहा है."
    )


def test_devanagari_input_unchanged() -> None:
    text = "बिल्कुल गुरुभाई, अभी नोटपैड खोल रहा हूँ।"
    assert prepare_speech_text(text) == text


def test_english_greeting_without_hindi_grammar_unchanged() -> None:
    text = "Hello Gurubhai, how are you today?"
    assert prepare_speech_text(text) == text


def test_ai_abbreviation_mapping_in_hinglish() -> None:
    assert prepare_speech_text("AI aur API kya hain?") == "एआई और एपीआई क्या हैं?"


def test_racchha_ai_phrase_mapping() -> None:
    result = prepare_speech_text_detailed("Welcome to Racchha AI.")
    assert result.speech == "Welcome to Racchha AI."
    assert result.replacements == ()

    hinglish = prepare_speech_text_detailed("Racchha AI kya hai?")
    assert hinglish.speech == "रच्छा एआई क्या है?"
    assert ("Racchha AI", "रच्छा एआई") in hinglish.replacements


def test_punctuation_preserved_in_hinglish() -> None:
    text = "Racchha AI, kya haal hai? Main theek hoon!"
    assert prepare_speech_text(text) == "रच्छा एआई, क्या हाल है? मैं theek हूँ!"


def test_original_text_is_not_mutated() -> None:
    original = "Racchha AI can open Notepad."
    snapshot = original
    prepare_speech_text(original)
    assert original == snapshot


def test_url_with_hinglish_context() -> None:
    text = "Docs yahan hain: https://example.com/python AI guide"
    assert prepare_speech_text(text) == (
        "Docs yahan हैं: https://example.com/python एआई guide"
    )


def test_windows_path_with_hinglish_context() -> None:
    text = r"File C:\Projects\Racchha\main.py mein Python code hai."
    assert prepare_speech_text(text) == (
        r"File C:\Projects\Racchha\main.py में पाइथन code है."
    )


def test_empty_and_whitespace_safe() -> None:
    assert prepare_speech_text("") == ""
    assert prepare_speech_text("   ") == ""


def test_fallback_synthesizer_passes_normalized_text_to_primary() -> None:
    primary = MagicMock()
    fallback = MagicMock()
    synthesizer = FallbackTtsSynthesizer(primary=primary, fallback=fallback)

    synthesizer.speak("Racchha AI Notepad kholo.")

    primary.speak.assert_called_once_with("रच्छा एआई नोटपैड खोलो.")
    fallback.speak.assert_not_called()
