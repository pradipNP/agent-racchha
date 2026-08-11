"""Application service for speech transcription."""

from __future__ import annotations

from app.core.speech.protocol import SpeechRecognizer
from app.domain.schemas.speech import SpeechTranscriptionResponse


class SpeechService:
    """Coordinates speech recognition without coupling routes to a concrete engine."""

    def __init__(self, recognizer: SpeechRecognizer) -> None:
        self._recognizer = recognizer

    def transcribe(self, audio_bytes: bytes, content_type: str | None) -> SpeechTranscriptionResponse:
        text = self._recognizer.transcribe(audio_bytes, content_type)
        return SpeechTranscriptionResponse(text=text)
