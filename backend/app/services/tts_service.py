"""Application service for text-to-speech output."""

from __future__ import annotations

from app.core.logger.logger import get_logger
from app.core.speech.protocol import SpeechSynthesizer


class TTSService:
    """Coordinates speech synthesis without coupling callers to a concrete engine."""

    def __init__(self, synthesizer: SpeechSynthesizer) -> None:
        self._synthesizer = synthesizer
        self._logger = get_logger(__name__)

    def speak(self, text: str) -> None:
        """Speak text aloud. Failures are logged and do not propagate."""
        normalized = text.strip()
        if not normalized:
            return

        try:
            self._synthesizer.speak(normalized)
        except Exception as exc:
            self._logger.warning("Text-to-speech failed: %s", exc)

    def speak_many(self, texts: list[str]) -> None:
        """Speak multiple messages sequentially in the given order."""
        for text in texts:
            self.speak(text)
