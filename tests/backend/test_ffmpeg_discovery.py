"""Tests for FFmpeg discovery and WebM transcription wiring."""

from __future__ import annotations

import io
import os
import shutil
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydub import AudioSegment
from pydub.utils import get_prober_name, which as pydub_which

from app.core.speech.errors import SpeechDecoderUnavailableError
from app.core.speech.ffmpeg_discovery import (
    discover_ffmpeg_executable,
    ensure_pydub_ffmpeg_configured,
    reset_pydub_ffmpeg_configuration,
)
from app.core.speech.recognizer import SpeechRecognitionAdapter, _resolve_audio_format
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


@pytest.fixture(autouse=True)
def reset_ffmpeg_configuration() -> None:
    reset_pydub_ffmpeg_configuration()
    yield
    reset_pydub_ffmpeg_configuration()


def test_discover_ffmpeg_executable_checks_path_and_common_windows_dirs(
    tmp_path, monkeypatch
) -> None:
    ffmpeg_dir = tmp_path / "ffmpeg" / "bin"
    ffmpeg_dir.mkdir(parents=True)
    ffmpeg_exe = ffmpeg_dir / "ffmpeg.exe"
    ffmpeg_exe.write_text("stub", encoding="utf-8")

    monkeypatch.delenv("FFMPEG_PATH", raising=False)
    monkeypatch.delenv("FFMPEG_BINARY", raising=False)
    monkeypatch.setenv("ProgramFiles", str(tmp_path))

    with patch("app.core.speech.ffmpeg_discovery.shutil.which", return_value=None):
        discovered = discover_ffmpeg_executable()

    assert discovered == ffmpeg_exe.resolve()


def test_discover_ffmpeg_executable_honors_explicit_setting(tmp_path) -> None:
    ffmpeg_dir = tmp_path / "custom" / "bin"
    ffmpeg_dir.mkdir(parents=True)
    ffmpeg_exe = ffmpeg_dir / "ffmpeg.exe"
    ffmpeg_exe.write_text("stub", encoding="utf-8")

    assert discover_ffmpeg_executable(str(ffmpeg_dir)) == ffmpeg_exe.resolve()


def test_missing_ffmpeg_raises_clear_decoder_error() -> None:
    with patch(
        "app.core.speech.ffmpeg_discovery.discover_ffmpeg_executable",
        return_value=None,
    ):
        with pytest.raises(SpeechDecoderUnavailableError, match="FFmpeg is required"):
            ensure_pydub_ffmpeg_configured()


def test_webm_decode_configures_ffmpeg_before_pydub() -> None:
    adapter = SpeechRecognitionAdapter()
    fake_wav = _build_wav_bytes()

    with (
        patch(
            "app.core.speech.recognizer.ensure_pydub_ffmpeg_configured",
            return_value=(Path("C:/ffmpeg/bin/ffmpeg.exe"), Path("C:/ffmpeg/bin/ffprobe.exe")),
        ) as mock_configure,
        patch("app.core.speech.recognizer.AudioSegment.from_file") as mock_from_file,
    ):
        segment = MagicMock()
        mock_from_file.return_value = segment
        segment.export.side_effect = lambda buffer, format: buffer.write(fake_wav)

        result = adapter._ensure_wav(b"fake-webm-bytes", "audio/webm;codecs=opus")

    assert result == fake_wav
    mock_configure.assert_called_once()
    mock_from_file.assert_called_once()
    assert mock_from_file.call_args.kwargs["format"] == "webm"


def test_wav_input_does_not_require_ffmpeg_configuration() -> None:
    adapter = SpeechRecognitionAdapter()
    wav_bytes = _build_wav_bytes()

    with patch("app.core.speech.recognizer.ensure_pydub_ffmpeg_configured") as mock_configure:
        result = adapter._ensure_wav(wav_bytes, "audio/wav")

    assert result == wav_bytes
    mock_configure.assert_not_called()


def test_transcribe_endpoint_returns_503_when_ffmpeg_missing() -> None:
    recognizer = MagicMock()
    recognizer.transcribe.side_effect = SpeechDecoderUnavailableError(
        "FFmpeg is required to decode WebM/Opus recordings but was not found."
    )

    from app.dependencies import get_speech_service

    app.dependency_overrides[get_speech_service] = lambda: SpeechService(recognizer=recognizer)

    try:
        response = client.post(
            "/speech/transcribe",
            files={"audio": ("sample.webm", b"fake-webm", "audio/webm;codecs=opus")},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert "FFmpeg is required" in response.json()["detail"]


def test_resolve_audio_format_accepts_webm_opus_codec_suffix() -> None:
    assert _resolve_audio_format("audio/webm;codecs=opus") == "webm"
    assert _resolve_audio_format("audio/webm") == "webm"
    assert _resolve_audio_format("audio/ogg;codecs=opus") == "ogg"


def _create_ffmpeg_stub_bin(tmp_path: Path) -> tuple[Path, Path, Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    ffmpeg_exe = bin_dir / "ffmpeg.exe"
    ffprobe_exe = bin_dir / "ffprobe.exe"
    ffmpeg_exe.write_text("stub", encoding="utf-8")
    ffprobe_exe.write_text("stub", encoding="utf-8")
    return bin_dir, ffmpeg_exe, ffprobe_exe


def _path_occurrences_in_path(directory: Path) -> int:
    target = directory.resolve()
    return sum(
        1
        for entry in os.environ.get("PATH", "").split(os.pathsep)
        if entry and Path(entry).resolve() == target
    )


def test_ensure_pydub_configures_converter_and_process_path(tmp_path, monkeypatch) -> None:
    bin_dir, ffmpeg_exe, ffprobe_exe = _create_ffmpeg_stub_bin(tmp_path)

    monkeypatch.delenv("FFMPEG_PATH", raising=False)
    monkeypatch.delenv("FFMPEG_BINARY", raising=False)
    monkeypatch.setenv("PATH", "")

    configured_ffmpeg, configured_ffprobe = ensure_pydub_ffmpeg_configured(str(bin_dir))

    assert configured_ffmpeg.resolve() == ffmpeg_exe.resolve()
    assert configured_ffprobe.resolve() == ffprobe_exe.resolve()
    assert Path(str(AudioSegment.converter)).resolve() == ffmpeg_exe.resolve()
    assert bin_dir.resolve().as_posix() in os.environ["PATH"].replace("\\", "/")
    assert Path(shutil.which("ffmpeg") or "").resolve() == ffmpeg_exe.resolve()
    assert Path(shutil.which("ffprobe") or "").resolve() == ffprobe_exe.resolve()


def test_ensure_pydub_path_prepend_is_idempotent(tmp_path, monkeypatch) -> None:
    bin_dir, _, _ = _create_ffmpeg_stub_bin(tmp_path)

    monkeypatch.delenv("FFMPEG_PATH", raising=False)
    monkeypatch.delenv("FFMPEG_BINARY", raising=False)
    monkeypatch.setenv("PATH", "")

    ensure_pydub_ffmpeg_configured(str(bin_dir))
    ensure_pydub_ffmpeg_configured(str(bin_dir))

    assert _path_occurrences_in_path(bin_dir) == 1


def test_ensure_pydub_makes_pydub_prober_lookup_resolve(tmp_path, monkeypatch) -> None:
    bin_dir, _, ffprobe_exe = _create_ffmpeg_stub_bin(tmp_path)

    monkeypatch.delenv("FFMPEG_PATH", raising=False)
    monkeypatch.delenv("FFMPEG_BINARY", raising=False)
    monkeypatch.setenv("PATH", "")

    ensure_pydub_ffmpeg_configured(str(bin_dir))

    prober_name = get_prober_name()
    resolved_prober = pydub_which(prober_name)

    assert resolved_prober is not None
    assert Path(resolved_prober).resolve() == ffprobe_exe.resolve()


def test_webm_decode_does_not_raise_file_not_found_with_real_ffmpeg() -> None:
    ffmpeg = discover_ffmpeg_executable()
    if ffmpeg is None:
        pytest.skip("FFmpeg is not installed on this machine.")

    ffprobe = ffmpeg.parent / "ffprobe.exe"
    if not ffprobe.is_file():
        pytest.skip("FFprobe is not installed alongside FFmpeg on this machine.")

    reset_pydub_ffmpeg_configuration()
    ensure_pydub_ffmpeg_configured()

    try:
        AudioSegment.from_file(io.BytesIO(b"not-valid-webm"), format="webm")
    except FileNotFoundError as exc:
        pytest.fail(f"FileNotFoundError should not occur when ffprobe is on PATH: {exc}")
    except Exception:
        pass
