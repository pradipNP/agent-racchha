"""Fallback wrapper that prefers OneCore TTS and falls back to SAPI5."""

from __future__ import annotations

from app.core.logger.logger import get_logger
from app.core.speech.protocol import SpeechSynthesizer
from app.core.speech.speech_text_normalizer import prepare_speech_text


class FallbackTtsSynthesizer:
    """Try the primary synthesizer first, then the fallback on any failure."""

    def __init__(self, primary: SpeechSynthesizer, fallback: SpeechSynthesizer) -> None:
        self._primary = primary
        self._fallback = fallback
        self._logger = get_logger(__name__)

    def speak(self, text: str) -> None:
        normalized = text.strip()
        if not normalized:
            return

        speech_text = prepare_speech_text(normalized)

        try:
            self._primary.speak(speech_text)
        except Exception as exc:
            self._logger.warning(
                "Primary TTS backend failed (%s); falling back to SAPI5.",
                exc,
            )
            self._fallback.speak(speech_text)
