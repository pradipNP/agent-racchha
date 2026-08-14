"""Configuration helpers for Windows SAPI text-to-speech."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

# Preference order when the configured voice is unavailable or not set.
# Matches against the Windows voice display name (case-insensitive).
DEFAULT_VOICE_PREFERENCES: tuple[str, ...] = (
    "Hemant",
    "Madhur",
    "Swara",
    "Heera",
    "Ravi",
    "hi-IN",
    "Hindi",
    "en-IN",
    "India",
    "Zira",
)


@dataclass(frozen=True, slots=True)
class VoiceSelection:
    description: str | None
    preference_matched: bool

SENTENCE_PAUSE_MS = 450
_CLAUSE_PAUSE_MS = 280
_PUNCTUATION_PATTERN = re.compile(r"([,.!?;:।])")


@dataclass(frozen=True, slots=True)
class TtsConfig:
    voice_preference: str | None = None
    rate_wpm: int = 175
    volume: float = 0.88
    enable_pauses: bool = True


def normalize_volume(volume: float) -> float:
    return max(0.0, min(1.0, volume))


def normalize_rate_wpm(rate_wpm: int) -> int:
    return max(80, min(220, rate_wpm))


def wpm_to_sapi_rate(rate_wpm: int) -> int:
    """Convert words-per-minute into the SAPI Rate scale (-10 to 10)."""
    normalized = normalize_rate_wpm(rate_wpm)
    # Coefficients used by pyttsx3's SAPI5 driver for desktop voices.
    words_per_minute_base = 156.63
    rate_base = 1.11
    try:
        return max(-10, min(10, int(math.log(normalized / words_per_minute_base, rate_base))))
    except (ValueError, ZeroDivisionError):
        return -2


def wpm_to_speaking_rate(rate_wpm: int) -> float:
    """
    Map Racchha's WPM setting to WinRT SpeakingRate.

    WinRT SpeakingRate uses 1.0 as the voice's built-in default pace (not WPM).
    Racchha anchors that to ~200 WPM and scales linearly:

        SpeakingRate = WPM / 200

    Reference points:
        140 WPM -> 0.70  (deliberately slow)
        175 WPM -> 0.88  (Racchha default: natural conversational Hindi/Hinglish)
        200 WPM -> 1.00  (voice-native pace)
    """
    normalized = normalize_rate_wpm(rate_wpm)
    speaking_rate = normalized / 200.0
    return max(0.5, min(2.0, round(speaking_rate, 2)))


def select_voice_description(
    available_descriptions: list[str],
    *,
    voice_preference: str | None = None,
    preferences: tuple[str, ...] = DEFAULT_VOICE_PREFERENCES,
) -> str | None:
    """Pick the best installed voice description for the configured preference."""
    return resolve_voice_selection(
        available_descriptions,
        voice_preference=voice_preference,
        preferences=preferences,
    ).description


def resolve_voice_selection(
    available_descriptions: list[str],
    *,
    voice_preference: str | None = None,
    preferences: tuple[str, ...] = DEFAULT_VOICE_PREFERENCES,
) -> VoiceSelection:
    """Resolve a voice, noting whether the configured preference was found."""
    if not available_descriptions:
        return VoiceSelection(description=None, preference_matched=False)

    candidates = [description for description in available_descriptions if description]

    if voice_preference:
        preference = voice_preference.strip().lower()
        for description in candidates:
            if preference in description.lower():
                return VoiceSelection(description=description, preference_matched=True)

    for token in preferences:
        token_lower = token.lower()
        for description in candidates:
            if token_lower in description.lower():
                return VoiceSelection(description=description, preference_matched=False)

    return VoiceSelection(description=candidates[0], preference_matched=False)


def _escape_xml(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def prepare_speech_text(text: str, *, enable_pauses: bool = True) -> str:
    """Prepare plain text for SAPI, optionally inserting natural pause markers."""
    normalized = " ".join(text.split())
    if not normalized:
        return ""

    if not enable_pauses:
        return normalized

    parts = _PUNCTUATION_PATTERN.split(normalized)
    if len(parts) == 1:
        return f"<speak>{_escape_xml(normalized)}</speak>"

    chunks: list[str] = ["<speak>"]
    for part in parts:
        if not part:
            continue
        if _PUNCTUATION_PATTERN.fullmatch(part):
            pause_ms = SENTENCE_PAUSE_MS if part in ".!?।" else _CLAUSE_PAUSE_MS
            chunks.append(f'<break time="{pause_ms}ms"/>')
        else:
            chunks.append(_escape_xml(part))
    chunks.append("</speak>")
    return "".join(chunks)


def prepare_winrt_ssml(text: str, *, language: str = "en-IN") -> str:
    """Prepare SSML 1.1 text for WinRT SpeechSynthesis."""
    normalized = " ".join(text.split())
    if not normalized:
        return ""

    parts = _PUNCTUATION_PATTERN.split(normalized)
    if len(parts) == 1:
        body = _escape_xml(normalized)
    else:
        body_parts: list[str] = []
        for part in parts:
            if not part:
                continue
            if _PUNCTUATION_PATTERN.fullmatch(part):
                pause_ms = SENTENCE_PAUSE_MS if part in ".!?।" else _CLAUSE_PAUSE_MS
                body_parts.append(f'<break time="{pause_ms}ms"/>')
            else:
                body_parts.append(_escape_xml(part))
        body = "".join(body_parts)

    return (
        "<speak version='1.0' "
        "xmlns='http://www.w3.org/2001/10/synthesis' "
        f"xml:lang='{language}'>{body}</speak>"
    )
