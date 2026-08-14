"""Default speech recognizer backed by the SpeechRecognition library."""

from __future__ import annotations

import io
from typing import Final

import speech_recognition as sr
from pydub import AudioSegment

from app.core.config import settings
from app.core.logger.logger import get_logger
from app.core.speech.errors import (
    SpeechAudioFormatError,
    SpeechDecoderUnavailableError,
    SpeechServiceUnavailableError,
    SpeechTranscriptionError,
)
from app.core.speech.ffmpeg_discovery import ensure_pydub_ffmpeg_configured

_SUPPORTED_CONTENT_TYPES: Final[dict[str, str]] = {
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/webm": "webm",
    "audio/webm;codecs=opus": "webm",
    "audio/ogg": "ogg",
    "audio/ogg;codecs=opus": "ogg",
    "audio/mpeg": "mp3",
    "audio/mp4": "mp4",
}

_WAV_CONTENT_TYPES: Final[frozenset[str]] = frozenset({"audio/wav", "audio/x-wav"})


def _resolve_audio_format(content_type: str | None) -> str:
    """Map upload content types (including codec suffixes) to pydub formats."""
    if not content_type:
        return "webm"

    normalized = content_type.strip().lower()

    if normalized in _SUPPORTED_CONTENT_TYPES:
        return _SUPPORTED_CONTENT_TYPES[normalized]

    base_type = normalized.split(";", 1)[0]
    if base_type in _SUPPORTED_CONTENT_TYPES:
        return _SUPPORTED_CONTENT_TYPES[base_type]

    raise SpeechAudioFormatError(
        f"Unsupported or invalid audio format: {content_type}"
    )


class SpeechRecognitionAdapter:
    """
    Transcribes audio using the SpeechRecognition library.

    Uses Google's free web speech API by default (requires internet).
    Audio is converted to WAV before recognition when necessary.
    """

    def __init__(self, language: str = "en-US") -> None:
        self._language = language
        self._recognizer = sr.Recognizer()
        self._logger = get_logger(__name__)

    def transcribe(self, audio_bytes: bytes, content_type: str | None = None) -> str:
        if not audio_bytes:
            raise SpeechAudioFormatError("Audio payload is empty.")

        wav_bytes = self._ensure_wav(audio_bytes, content_type)

        try:
            with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
                audio = self._recognizer.record(source)
            text = self._recognizer.recognize_google(audio, language=self._language)
        except sr.UnknownValueError as exc:
            raise SpeechTranscriptionError(
                "Could not understand the recorded audio."
            ) from exc
        except sr.RequestError as exc:
            raise SpeechServiceUnavailableError(
                "Speech recognition service is unavailable."
            ) from exc
        except OSError as exc:
            raise SpeechAudioFormatError(
                "Unable to decode the uploaded audio file."
            ) from exc

        normalized = text.strip()
        if not normalized:
            raise SpeechTranscriptionError("Transcription returned empty text.")

        self._logger.info("Transcribed audio to text: %s", normalized)
        return normalized

    def _ensure_wav(self, audio_bytes: bytes, content_type: str | None) -> bytes:
        normalized_type = (content_type or "").strip().lower()
        base_type = normalized_type.split(";", 1)[0] if normalized_type else ""

        if base_type in _WAV_CONTENT_TYPES or (
            content_type is None and audio_bytes[:4] == b"RIFF"
        ):
            return audio_bytes

        audio_format = _resolve_audio_format(content_type)

        try:
            ensure_pydub_ffmpeg_configured(settings.ffmpeg_path)
            segment = AudioSegment.from_file(
                io.BytesIO(audio_bytes),
                format=audio_format,
            )
            wav_buffer = io.BytesIO()
            segment.export(wav_buffer, format="wav")
            return wav_buffer.getvalue()
        except SpeechDecoderUnavailableError:
            raise
        except Exception as exc:
            raise SpeechAudioFormatError(
                f"Unable to decode audio format '{content_type or 'unknown'}'. "
                "Ensure FFmpeg is installed and accessible."
            ) from exc
