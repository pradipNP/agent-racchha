"""Unit tests for ContextEngine."""

from __future__ import annotations

from datetime import UTC

import pytest

from app.core.context.context_engine import ContextEngine


@pytest.fixture
def context_engine() -> ContextEngine:
    return ContextEngine(session_id="test-session-001")


def test_initial_context_is_empty(context_engine: ContextEngine) -> None:
    context = context_engine.get_context()

    assert context.session_id == "test-session-001"
    assert context.last_normalized_command is None
    assert context.last_plugin_executed is None
    assert context.last_application_referenced is None
    assert context.timestamp is None
    assert context.recent_turns == ()
    assert context.last_user_utterance is None
    assert context.last_assistant_message is None
    assert context.last_intent_mode is None
    assert context.last_referent is None
    assert context.computer is None
    assert context.active_goal is None


def test_update_stores_session_fields(context_engine: ContextEngine) -> None:
    snapshot = context_engine.update(
        normalized_command="open notepad",
        plugin_executed="SystemPlugin",
        application_referenced="notepad",
    )

    assert snapshot.last_normalized_command == "open notepad"
    assert snapshot.last_plugin_executed == "SystemPlugin"
    assert snapshot.last_application_referenced == "notepad"
    assert snapshot.timestamp is not None
    assert snapshot.timestamp.tzinfo == UTC


def test_get_context_returns_latest_snapshot(context_engine: ContextEngine) -> None:
    context_engine.update(
        normalized_command="open calculator",
        plugin_executed="SystemPlugin",
        application_referenced="calculator",
    )

    context = context_engine.get_context()

    assert context.last_normalized_command == "open calculator"
    assert context.last_plugin_executed == "SystemPlugin"
    assert context.last_application_referenced == "calculator"


def test_update_overwrites_previous_state(context_engine: ContextEngine) -> None:
    context_engine.update(
        normalized_command="open notepad",
        plugin_executed="SystemPlugin",
        application_referenced="notepad",
    )
    first_timestamp = context_engine.get_context().timestamp

    context_engine.update(
        normalized_command="open chrome",
        plugin_executed="ChromePlugin",
        application_referenced="chrome",
    )
    context = context_engine.get_context()

    assert context.last_normalized_command == "open chrome"
    assert context.last_plugin_executed == "ChromePlugin"
    assert context.last_application_referenced == "chrome"
    assert context.timestamp is not None
    assert first_timestamp is not None
    assert context.timestamp >= first_timestamp


def test_clear_resets_mutable_fields_but_keeps_session_id(
    context_engine: ContextEngine,
) -> None:
    context_engine.update(
        normalized_command="open paint",
        plugin_executed="SystemPlugin",
        application_referenced="paint",
    )

    context_engine.clear()
    context = context_engine.get_context()

    assert context.session_id == "test-session-001"
    assert context.last_normalized_command is None
    assert context.last_plugin_executed is None
    assert context.last_application_referenced is None
    assert context.timestamp is None
    assert context.recent_turns == ()
    assert context.last_user_utterance is None
    assert context.last_assistant_message is None
    assert context.last_intent_mode is None
    assert context.last_referent is None
    assert context.computer is None
    assert context.active_goal is None


def test_record_interaction_stores_turn(context_engine: ContextEngine) -> None:
    snapshot = context_engine.record_interaction(
        user_message="Racchha Gurubhai, kya haal hai?",
        assistant_message="Main bilkul badhiya hoon Gurubhai!",
        mode="conversation",
        canonical_command=None,
        referent=None,
    )

    assert snapshot.last_user_utterance == "Racchha Gurubhai, kya haal hai?"
    assert snapshot.last_assistant_message == "Main bilkul badhiya hoon Gurubhai!"
    assert snapshot.last_intent_mode == "conversation"
    assert len(snapshot.recent_turns) == 1
    assert snapshot.recent_turns[0].user_message == "Racchha Gurubhai, kya haal hai?"


def test_session_id_generated_when_not_provided() -> None:
    engine = ContextEngine()

    assert engine.session_id
    assert len(engine.session_id) == 36
