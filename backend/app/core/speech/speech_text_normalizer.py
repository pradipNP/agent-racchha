"""Speech-only pronunciation normalization for local TTS engines."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

_DEVANAGARI_PATTERN = re.compile(r"[\u0900-\u097F]")
_TOKEN_PATTERN = re.compile(r"(\s+|[^\w\s]|\w+)")
_WORD_CORE_PATTERN = re.compile(r"^([^\w]*)([\w]+)([^\w]*)$")

# Longest phrases first.
_PHRASE_MAPPINGS: tuple[tuple[str, str], ...] = (
    ("Racchha Gurubhai", "रच्छा गुरुभाई"),
    ("Racchha Guru Bhai", "रच्छा गुरुभाई"),
    ("Racchha AI", "रच्छा एआई"),
    ("Racchha", "रच्छा"),
)

_PRODUCT_MAPPINGS: tuple[tuple[str, str], ...] = (
    ("YouTube", "यूट्यूब"),
    ("Notepad", "नोटपैड"),
    ("Python", "पाइथन"),
    ("Chrome", "क्रोम"),
    ("Windows", "विंडोज़"),
    ("Google", "Google"),
    ("Wi-Fi", "वाई-फाई"),
    ("WiFi", "वाई-फाई"),
)

_ABBREVIATION_MAPPINGS: tuple[tuple[str, str], ...] = (
    ("HTTPS", "एचटीटीपीएस"),
    ("HTTP", "एचटीटीपी"),
    ("HTML", "एचटीएमएल"),
    ("API", "एपीआई"),
    ("CPU", "सीपीयू"),
    ("GPU", "जीपीयू"),
    ("USB", "यूएसबी"),
    ("URL", "यूआरएल"),
    ("SQL", "एसक्यूएल"),
    ("CSS", "सीएसएस"),
    ("RAM", "रैम"),
    ("ROM", "रोम"),
    ("AI", "एआई"),
    ("PC", "पीसी"),
    ("JS", "जेएस"),
)

# Roman Hindi / Hinglish tokens converted only in Hinglish mode.
_HINGLISH_WORD_MAP: dict[str, str] = {
    "abhi": "अभी",
    "aur": "और",
    "aaj": "आज",
    "apna": "अपना",
    "bana": "बना",
    "bilkul": "बिल्कुल",
    "chal": "चल",
    "computer": "कंप्यूटर",
    "control": "कंट्रोल",
    "gurubhai": "गुरुभाई",
    "haal": "हाल",
    "hai": "है",
    "hain": "हैं",
    "hello": "हेलो",
    "hoon": "हूँ",
    "hota": "होता",
    "hum": "हम",
    "kar": "कर",
    "karo": "करो",
    "karna": "करना",
    "ke": "के",
    "kholo": "खोलो",
    "khol": "खोल",
    "ko": "को",
    "kya": "क्या",
    "likho": "लिखो",
    "main": "मैं",
    "mein": "में",
    "par": "पर",
    "raha": "रहा",
    "rahe": "रहे",
    "rahi": "रही",
    "search": "सर्च",
    "system": "सिस्टम",
    "through": "through",
}

# Grammar particles that signal Hinglish; vocabulary like "hello" is converted only
# after the sentence is already classified as Hinglish.
_HINDI_GRAMMAR_MARKERS = frozenset(
    {
        "abhi",
        "aur",
        "aaj",
        "apna",
        "bana",
        "bilkul",
        "chal",
        "hai",
        "hain",
        "hoon",
        "hota",
        "hoti",
        "hote",
        "hum",
        "karo",
        "karna",
        "kholo",
        "khol",
        "kya",
        "likho",
        "main",
        "mein",
        "par",
        "raha",
        "rahi",
        "rahe",
    }
)

_ENGLISH_MARKERS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "can",
        "for",
        "how",
        "is",
        "it",
        "of",
        "open",
        "or",
        "search",
        "the",
        "this",
        "that",
        "today",
        "to",
        "with",
        "you",
        "your",
    }
)

_PROTECTED_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"https?://[^\s]+", re.IGNORECASE),
    re.compile(r"[A-Za-z]:\\[^\s]*"),
    re.compile(r"\\[^\s\\]+(?:\\[^\s\\]+)+"),
    re.compile(r"\b\d+(?:\.\d+)?\b"),
)


class _SpeechLanguageMode(str, Enum):
    DEVANAGARI = "devanagari"
    ENGLISH = "english"
    HINGLISH = "hinglish"


@dataclass(frozen=True, slots=True)
class SpeechPreparationResult:
    """Original display text plus the speech-only transformed text."""

    original: str
    speech: str
    replacements: tuple[tuple[str, str], ...]


def prepare_speech_text(text: str) -> str:
    """Return a speech-only version of text; the input string is never modified."""
    return prepare_speech_text_detailed(text).speech


def prepare_speech_text_detailed(text: str) -> SpeechPreparationResult:
    """Normalize pronunciation for TTS while preserving protected technical strings."""
    original = text
    normalized = " ".join(text.split())
    if not normalized:
        return SpeechPreparationResult(original=original, speech="", replacements=())

    mode = _detect_language_mode(normalized)
    if mode is _SpeechLanguageMode.DEVANAGARI:
        return SpeechPreparationResult(original=original, speech=normalized, replacements=())

    protected: list[str] = []
    working = normalized

    def _protect(match: re.Match[str]) -> str:
        protected.append(match.group(0))
        return f"__PROTECTED_{len(protected) - 1}__"

    for pattern in _PROTECTED_PATTERNS:
        working = pattern.sub(_protect, working)

    replacements: list[tuple[str, str]] = []

    if mode is _SpeechLanguageMode.HINGLISH:
        working = _apply_phrase_mappings(working, replacements)
        working = _apply_brand_and_abbreviation_mappings(working, replacements)
        working = _apply_hinglish_word_mappings(working, replacements)

    for index, value in enumerate(protected):
        working = working.replace(f"__PROTECTED_{index}__", value)

    return SpeechPreparationResult(
        original=original,
        speech=working,
        replacements=tuple(replacements),
    )


def _detect_language_mode(text: str) -> _SpeechLanguageMode:
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return _SpeechLanguageMode.ENGLISH

    devanagari_count = len(_DEVANAGARI_PATTERN.findall(text))
    if devanagari_count >= max(1, len(letters) // 4):
        return _SpeechLanguageMode.DEVANAGARI

    words = [match.group(0) for match in re.finditer(r"[A-Za-z]+", text)]
    lowered = [word.lower() for word in words]
    if not lowered:
        return _SpeechLanguageMode.ENGLISH

    if any(word in _HINDI_GRAMMAR_MARKERS for word in lowered):
        return _SpeechLanguageMode.HINGLISH

    english_signals = sum(1 for word in lowered if word in _ENGLISH_MARKERS)
    if english_signals >= 1:
        return _SpeechLanguageMode.ENGLISH

    return _SpeechLanguageMode.ENGLISH


def _apply_phrase_mappings(text: str, replacements: list[tuple[str, str]]) -> str:
    working = text
    for source, target in _PHRASE_MAPPINGS:
        working, applied = _replace_token(working, source, target, ignore_case=True)
        if applied:
            replacements.append((source, target))
    return working


def _apply_brand_and_abbreviation_mappings(
    text: str, replacements: list[tuple[str, str]]
) -> str:
    working = text
    for source, target in _PRODUCT_MAPPINGS:
        working, applied = _replace_token(working, source, target, ignore_case=False)
        if applied:
            replacements.append((source, target))
    for source, target in _ABBREVIATION_MAPPINGS:
        working, applied = _replace_token(working, source, target, ignore_case=False)
        if applied:
            replacements.append((source, target))
    return working


def _apply_hinglish_word_mappings(
    text: str, replacements: list[tuple[str, str]]
) -> str:
    parts: list[str] = []
    for token in _TOKEN_PATTERN.findall(text):
        if token.isspace() or not token.strip() or token.startswith("__PROTECTED_"):
            parts.append(token)
            continue
        if not re.fullmatch(r"\w+", token):
            parts.append(token)
            continue
        mapped = _map_hinglish_word(token)
        if mapped != token:
            replacements.append((token, mapped))
        parts.append(mapped)
    return "".join(parts)


def _map_hinglish_word(token: str) -> str:
    match = _WORD_CORE_PATTERN.match(token)
    if not match:
        return token

    prefix, core, suffix = match.groups()
    lower = core.lower()
    mapped_core = _HINGLISH_WORD_MAP.get(lower)
    if mapped_core is None:
        return token

    return f"{prefix}{mapped_core}{suffix}"


def _replace_token(
    text: str,
    source: str,
    target: str,
    *,
    ignore_case: bool,
) -> tuple[str, bool]:
    flags = re.IGNORECASE if ignore_case else 0
    pattern = re.compile(rf"(?<!\w){re.escape(source)}(?!\w)", flags)
    updated, count = pattern.subn(target, text)
    return updated, count > 0
