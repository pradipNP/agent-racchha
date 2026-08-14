"""Shared helpers for backend tests."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.core.intent.passthrough import PassthroughIntentResolver
from app.dependencies import (
    get_command_decomposer,
    get_command_engine,
    get_command_registry,
    get_context_engine,
    get_language_processor,
    get_task_executor,
    get_task_planner,
)
from app.services.command_service import CommandService
from app.services.tts_service import TTSService


def build_command_service(**overrides) -> CommandService:
    """Construct a CommandService with default backend dependencies."""
    params = {
        "command_engine": get_command_engine(),
        "language_processor": get_language_processor(),
        "context_engine": get_context_engine(),
        "command_registry": get_command_registry(),
        "command_decomposer": get_command_decomposer(),
        "intent_resolver": PassthroughIntentResolver(),
        "tts_service": TTSService(synthesizer=MagicMock()),
        "task_planner": get_task_planner(),
        "task_executor": get_task_executor(),
    }
    params.update(overrides)
    return CommandService(**params)
