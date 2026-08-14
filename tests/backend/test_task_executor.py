"""Tests for sequential task execution."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.core.command_engine.command_engine import CommandEngine, CommandExecutionResult
from app.core.command_engine.decomposer import CommandDecomposer
from app.core.context.context_engine import ContextEngine
from app.core.intent.models import ResolvedIntent
from app.core.nlp.processor import RuleBasedLanguageProcessor
from app.core.task.executor import TaskExecutor
from app.core.task.models import TASK_FAILURE_SPEECH, TASK_SUCCESS_SPEECH, TaskStep, VerificationSpec
from app.core.task.planner import TaskPlanner

def _planned_task(user_goal: str, commands: list[str]):
    planner = TaskPlanner(
        language_processor=RuleBasedLanguageProcessor(),
        command_decomposer=CommandDecomposer(),
    )
    context = ContextEngine(session_id="executor-test").get_context()
    intents = [
        ResolvedIntent(canonical_command=command, mode="execute")
        for command in commands
    ]
    plan = planner.plan(user_goal, intents, context=context, known_commands=commands)
    assert plan.task is not None
    return plan.task


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_executor_runs_all_steps_and_succeeds(mock_popen) -> None:
    from app.dependencies import get_command_engine, get_language_processor

    task = _planned_task(
        "open notepad then open calculator",
        ["open notepad", "open calculator"],
    )
    executor = TaskExecutor(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
    )

    result = executor.execute(task)

    assert result.status == "success"
    assert result.spoken_message == TASK_SUCCESS_SPEECH
    assert result.task.status == "succeeded"
    assert all(step.status == "succeeded" for step in result.task.steps)
    assert mock_popen.call_count == 2


@patch("app.core.plugins.system_plugin.subprocess.Popen", side_effect=FileNotFoundError)
def test_executor_stops_on_first_failure(mock_popen) -> None:
    from app.dependencies import get_command_engine, get_language_processor

    task = _planned_task(
        "open notepad then open calculator",
        ["open notepad", "open calculator"],
    )
    executor = TaskExecutor(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
    )

    result = executor.execute(task)

    assert result.status == "error"
    assert result.spoken_message == TASK_FAILURE_SPEECH
    assert result.task.status == "failed"
    assert result.task.steps[0].status == "failed"
    assert mock_popen.call_count == 1


def test_executor_does_not_mark_task_success_without_verified_step() -> None:
    task = _planned_task("open notepad", ["open notepad"])
    command_engine = MagicMock()
    command_engine.execute.return_value = __import__(
        "app.core.command_engine.command_engine",
        fromlist=["CommandExecutionResult"],
    ).CommandExecutionResult(
        plugin="SystemPlugin",
        status="success",
        message="Opened notepad",
        verified=False,
        evidence={"action": "open_notepad"},
    )
    executor = TaskExecutor(
        command_engine=command_engine,
        language_processor=RuleBasedLanguageProcessor(),
    )

    result = executor.execute(task)

    assert result.status == "error"
    assert result.spoken_message == TASK_FAILURE_SPEECH
