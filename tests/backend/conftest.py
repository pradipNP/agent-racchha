"""Shared pytest fixtures for backend tests."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.services.command_service import CommandService
from app.services.tts_service import TTSService

from helpers import build_command_service
def silent_tts(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Prevent live OneCore/SAPI5 playback during automated tests."""
    mock_synthesizer = MagicMock()
    mock_tts_service = TTSService(synthesizer=mock_synthesizer)

    import app.dependencies as dependencies

    original_get_tts_synthesizer = dependencies.get_tts_synthesizer
    original_get_tts_synthesizer.cache_clear()

    monkeypatch.setattr(dependencies, "get_tts_service", lambda: mock_tts_service)
    monkeypatch.setattr(dependencies, "get_tts_synthesizer", lambda: mock_synthesizer)

    yield mock_synthesizer

    original_get_tts_synthesizer.cache_clear()
