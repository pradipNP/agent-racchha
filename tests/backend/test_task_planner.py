"""Tests for task planning from resolved intents."""

from __future__ import annotations

from app.core.command_engine.decomposer import CommandDecomposer
from app.core.context.context_engine import ContextEngine
from app.core.intent.models import ResolvedIntent
from app.core.nlp.processor import RuleBasedLanguageProcessor
from app.core.task.planner import TaskPlanner


def test_planner_builds_sequential_steps_for_multiple_execute_intents() -> None:
    planner = TaskPlanner(
        language_processor=RuleBasedLanguageProcessor(),
        command_decomposer=CommandDecomposer(),
    )
    context = ContextEngine(session_id="planner-test").get_context()
    known_commands = ["open notepad", "open calculator"]
    intents = [
        ResolvedIntent(canonical_command="open notepad", mode="execute"),
        ResolvedIntent(canonical_command="open calculator", mode="execute"),
    ]

    plan = planner.plan(
        "open notepad then open calculator",
        intents,
        context=context,
        known_commands=known_commands,
    )

    assert plan.error is None
    assert plan.task is not None
    assert [step.canonical_command for step in plan.task.steps] == [
        "open notepad",
        "open calculator",
    ]
    assert plan.task.steps[1].depends_on == (plan.task.steps[0].id,)


def test_planner_preserves_intent_parameters_on_steps() -> None:
    planner = TaskPlanner(
        language_processor=RuleBasedLanguageProcessor(),
        command_decomposer=CommandDecomposer(),
    )
    context = ContextEngine(session_id="planner-params").get_context()
    intents = [
        ResolvedIntent(
            canonical_command="open notepad",
            mode="execute",
            parameters={"query": "hello"},
            referent="notepad",
        )
    ]

    plan = planner.plan(
        "open notepad",
        intents,
        context=context,
        known_commands=["open notepad"],
    )

    assert plan.task is not None
    assert plan.task.steps[0].parameters == {"query": "hello"}
    assert plan.task.steps[0].referent == "notepad"


def test_planner_rejects_unregistered_command() -> None:
    planner = TaskPlanner(
        language_processor=RuleBasedLanguageProcessor(),
        command_decomposer=CommandDecomposer(),
    )
    context = ContextEngine(session_id="planner-reject").get_context()
    intents = [
        ResolvedIntent(canonical_command="browser search", mode="execute"),
    ]

    plan = planner.plan(
        "browser search",
        intents,
        context=context,
        known_commands=["open notepad"],
    )

    assert plan.task is None
    assert plan.error is not None
    assert "not registered" in plan.error
