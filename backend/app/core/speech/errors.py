"""Speech recognition error types."""

from __future__ import annotations


class SpeechRecognitionError(Exception):
    """Base exception for speech recognition failures."""


class SpeechAudioFormatError(SpeechRecognitionError):
    """Raised when uploaded audio cannot be decoded."""


class SpeechTranscriptionError(SpeechRecognitionError):
    """Raised when audio could not be transcribed into text."""


class SpeechDecoderUnavailableError(SpeechRecognitionError):
    """Raised when FFmpeg/ffprobe is required but not available."""


class SpeechServiceUnavailableError(SpeechRecognitionError):
    """Raised when the recognition backend is unavailable."""
