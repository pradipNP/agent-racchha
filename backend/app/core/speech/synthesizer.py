"""Windows SAPI text-to-speech adapter."""

from __future__ import annotations

from app.core.logger.logger import get_logger


class WindowsSapiSynthesizer:
    """
    Speaks text using the Windows Speech API via pyttsx3.

    Uses the locally installed system voice; no external AI or cloud TTS API.
    """

    def __init__(self) -> None:
        self._logger = get_logger(__name__)

    def speak(self, text: str) -> None:
        import pyttsx3

        engine = pyttsx3.init()
        try:
            engine.say(text)
            engine.runAndWait()
        finally:
            engine.stop()
        self._logger.info("Spoke text via Windows SAPI: %s", text)
