"""Contracts for speech recognition implementations."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SpeechRecognizer(Protocol):
    """
    Interface for converting recorded audio into text.

    Alternative implementations (cloud STT, offline engines, OS-native APIs)
    can replace the default adapter without changing API routes or services.
    """

    def transcribe(self, audio_bytes: bytes, content_type: str | None = None) -> str:
        """Return recognized text from the provided audio payload."""


@runtime_checkable
class SpeechSynthesizer(Protocol):
    """
    Interface for converting text into spoken audio.

    Alternative implementations (cloud TTS, neural voices, OS-native APIs)
    can replace the default adapter without changing services or routes.
    """

    def speak(self, text: str) -> None:
        """Speak the provided text aloud using the underlying engine."""
