"""Unit tests for speech service and transcription endpoint."""

from __future__ import annotations

import io
import wave
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.core.speech.errors import SpeechTranscriptionError
from app.main import app
from app.services.speech_service import SpeechService

client = TestClient(app)


def _build_wav_bytes(duration_ms: int = 100, sample_rate: int = 16_000) -> bytes:
    buffer = io.BytesIO()
    sample_count = int(sample_rate * (duration_ms / 1000))

    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(b"\x00\x00" * sample_count)

    return buffer.getvalue()


def test_speech_service_delegates_to_recognizer() -> None:
    recognizer = MagicMock()
    recognizer.transcribe.return_value = "open notepad"
    service = SpeechService(recognizer=recognizer)

    response = service.transcribe(b"audio-bytes", "audio/wav")

    assert response.text == "open notepad"
    recognizer.transcribe.assert_called_once_with(b"audio-bytes", "audio/wav")


def test_transcribe_endpoint_returns_recognized_text() -> None:
    recognizer = MagicMock()
    recognizer.transcribe.return_value = "open calculator"

    from app.dependencies import get_speech_service

    app.dependency_overrides[get_speech_service] = lambda: SpeechService(recognizer=recognizer)

    try:
        response = client.post(
            "/speech/transcribe",
            files={"audio": ("sample.wav", _build_wav_bytes(), "audio/wav")},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"text": "open calculator"}


def test_resolve_audio_format_accepts_webm_opus_codec_suffix() -> None:
    from app.core.speech.recognizer import _resolve_audio_format

    assert _resolve_audio_format("audio/webm;codecs=opus") == "webm"
    assert _resolve_audio_format("audio/webm") == "webm"
    assert _resolve_audio_format("audio/ogg;codecs=opus") == "ogg"


def test_transcribe_endpoint_maps_transcription_errors_to_422() -> None:
    recognizer = MagicMock()
    recognizer.transcribe.side_effect = SpeechTranscriptionError("Could not understand the recorded audio.")

    from app.dependencies import get_speech_service

    app.dependency_overrides[get_speech_service] = lambda: SpeechService(recognizer=recognizer)

    try:
        response = client.post(
            "/speech/transcribe",
            files={"audio": ("sample.wav", _build_wav_bytes(), "audio/wav")},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    assert "Could not understand" in response.json()["detail"]
