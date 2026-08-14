"""Tests for task state in session context."""

from __future__ import annotations

from unittest.mock import patch

from app.core.context.context_engine import ContextEngine
from app.core.intent.models import ResolvedIntent
from app.domain.schemas.command import CommandRequest
from helpers import build_command_service


class _StaticIntentResolver:
    def __init__(self, intents: list[ResolvedIntent]) -> None:
        self._intents = intents

    def resolve(self, utterance, *, context, available_commands):
        _ = utterance
        _ = context
        _ = available_commands
        return self._intents


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_successful_task_updates_active_task_in_context(mock_popen) -> None:
    context_engine = ContextEngine(session_id="task-context")
    service = build_command_service(
        intent_resolver=_StaticIntentResolver(
            [ResolvedIntent(canonical_command="open notepad", mode="execute")]
        ),
        context_engine=context_engine,
    )

    service.execute(CommandRequest(command="open notepad"))

    context = context_engine.get_context()
    assert context.active_task_id is not None
    assert context.active_task is not None
    assert context.active_task.status == "succeeded"
    assert context.last_application_referenced == "notepad"


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_failed_task_records_failed_status_in_context(mock_popen) -> None:
    mock_popen.side_effect = FileNotFoundError
    context_engine = ContextEngine(session_id="task-context-failed")
    service = build_command_service(
        intent_resolver=_StaticIntentResolver(
            [ResolvedIntent(canonical_command="open notepad", mode="execute")]
        ),
        context_engine=context_engine,
    )

    service.execute(CommandRequest(command="open notepad"))

    context = context_engine.get_context()
    assert context.active_task is not None
    assert context.active_task.status == "failed"
