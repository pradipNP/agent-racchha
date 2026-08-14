"""Tests for computer control validation and goal execution."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from app.core.computer_control.action_validator import ActionValidationError, parse_goal_actions
from app.core.computer_control.models import ActionResult, ActionType, ComputerAction, UiSelector
from app.core.context.context_engine import ContextEngine
from app.core.goal.goal_executor import GoalExecutor
from app.core.goal.goal_planner import GoalPlan, GoalPlanner
from app.core.intent.ai_resolver import AiIntentResolver
from app.core.intent.fallback import FallbackIntentResolver
from app.core.intent.gemini_provider import GeminiIntentProvider
from app.core.intent.models import ResolvedIntent
from app.core.observation.models import ObservationSnapshot, UiElementNode, WindowInfo
from app.dependencies import get_command_service
from app.domain.schemas.command import CommandRequest
from app.services.tts_service import TTSService


def test_parse_goal_actions_rejects_forbidden_shell_parameter() -> None:
    raw = [{"action": "launch_application", "parameters": {"shell": "calc.exe"}}]
    with pytest.raises(ActionValidationError, match="Forbidden parameter"):
        parse_goal_actions(raw)


def test_parse_goal_actions_accepts_launch_notepad() -> None:
    raw = [{"action": "launch_application", "parameters": {"name": "notepad"}}]
    actions = parse_goal_actions(raw)
    assert actions[0].action == ActionType.LAUNCH_APPLICATION


def test_goal_planner_builds_validated_plan() -> None:
    planner = GoalPlanner()
    intents = [
        ResolvedIntent(
            canonical_command="",
            confidence=0.9,
            mode="goal",
            user_goal="Open Notepad",
            goal_actions=(
                {"action": "launch_application", "parameters": {"name": "notepad"}},
            ),
        )
    ]
    result = planner.plan("Notepad kholo", intents)
    assert result.error is None
    assert result.plan is not None
    assert len(result.plan.actions) == 1


def test_goal_executor_runs_actions_with_verification() -> None:
    executor = MagicMock()
    executor.execute.return_value = ActionResult(
        success=True,
        message="Launched notepad.",
        evidence={"application": "notepad"},
    )
    observation = MagicMock()
    observation.capture.return_value = ObservationSnapshot(
        foreground=WindowInfo(
            hwnd=1,
            title="Untitled - Notepad",
            process_name="notepad.exe",
            window_state="normal",
            is_foreground=True,
        ),
        summary="Notepad foreground",
    )
    goal_executor = GoalExecutor(
        action_executor=executor,
        observation_service=observation,
    )
    plan = GoalPlan(
        user_goal="Open Notepad",
        actions=(
            ComputerAction(
                action=ActionType.LAUNCH_APPLICATION,
                parameters={"name": "notepad"},
                expected={"application": "notepad"},
            ),
        ),
    )

    result = goal_executor.execute(plan, response_message="Done Gurubhai.")

    assert result.success is True
    assert result.spoken_message == "Done Gurubhai."
    executor.execute.assert_called_once()
    assert observation.capture.call_count >= 2
    assert result.evidence.get("initial_observation_summary") == "Notepad foreground"


def test_gemini_provider_parses_goal_intent() -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = json.dumps(
        {
            "intents": [
                {
                    "canonical_command": "",
                    "confidence": 0.95,
                    "parameters": {},
                    "referent": None,
                    "mode": "goal",
                    "clarification_message": None,
                    "response_message": "Theek hai Gurubhai.",
                    "user_goal": "Open D drive",
                    "goal_actions": [
                        {
                            "action": "navigate_path",
                            "parameters": {"drive": "D:"},
                            "expected": {"path": "D:\\"},
                            "description": "Open D drive",
                        }
                    ],
                }
            ]
        }
    )
    context = ContextEngine(session_id="goal-test").get_context()

    with patch.object(provider, "_generate_json", return_value=payload):
        result = provider.resolve_intents(
            "D drive kholo",
            context=context,
            available_commands=["open notepad"],
        )

    assert result[0].mode == "goal"
    assert len(result[0].goal_actions) == 1


@patch("app.core.computer_control.action_executor.ActionExecutor.execute")
def test_command_service_executes_goal_intent(mock_execute) -> None:
    mock_execute.return_value = ActionResult(
        success=True,
        message="Opened D:\\",
        evidence={"path": "D:\\"},
    )
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = json.dumps(
        {
            "intents": [
                {
                    "canonical_command": "",
                    "confidence": 0.95,
                    "parameters": {},
                    "referent": None,
                    "mode": "goal",
                    "clarification_message": None,
                    "response_message": "D drive khol diya.",
                    "user_goal": "Open D drive",
                    "goal_actions": [
                        {
                            "action": "navigate_path",
                            "parameters": {"drive": "D:"},
                            "expected": {"path": "D:\\"},
                            "description": "Open D drive",
                        }
                    ],
                }
            ]
        }
    )

    resolver = FallbackIntentResolver(
        primary=AiIntentResolver(provider=provider),
        fallback=MagicMock(),
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        service = get_command_service()
        service._intent_resolver = resolver
        service._tts_service = TTSService(synthesizer=MagicMock())

        response = service.execute(CommandRequest(command="D drive kholo"))

    assert response.plugin == "GoalExecutor"
    assert response.status == "success"
    mock_execute.assert_called_once()


@patch("app.core.computer_control.action_executor.ObservationService.capture")
@patch("app.core.computer_control.uia_controller.UiaController.click_element")
def test_semantic_click_uses_observation_discovery(mock_click, mock_capture) -> None:
    save_button = UiElementNode(
        name="Save",
        control_type="ButtonControl",
        automation_id="",
        class_name="Button",
        enabled=True,
        visible=True,
        depth=1,
    )
    root = UiElementNode(
        name="Untitled - Notepad",
        control_type="WindowControl",
        automation_id="",
        class_name="Notepad",
        enabled=True,
        visible=True,
        children=(save_button,),
    )
    snapshot = ObservationSnapshot(
        foreground=WindowInfo(hwnd=1, title="Untitled - Notepad", process_name="notepad.exe", is_foreground=True),
        ui_tree=root,
        ui_elements_flat=root.iter_flat(),
        summary="Save button visible",
    )
    mock_capture.return_value = snapshot
    mock_click.return_value = ActionResult(
        success=True,
        message="Element click succeeded.",
        evidence={"element_name": "Save"},
    )

    from app.core.computer_control.action_executor import ActionExecutor

    executor = ActionExecutor()
    result = executor.execute(
        ComputerAction(
            action=ActionType.CLICK_ELEMENT,
            parameters={
                "selector": {
                    "name": "Save",
                    "control_type": "Button",
                    "match_mode": "exact",
                }
            },
        )
    )

    assert result.success is True
    assert mock_click.call_count == 1
    refined: UiSelector = mock_click.call_args.args[0]
    assert refined.name == "Save"
    assert refined.match_mode == "exact"


@patch("app.core.computer_control.action_executor.ObservationService.capture")
def test_semantic_click_fails_when_discovery_misses(mock_capture) -> None:
    snapshot = ObservationSnapshot(
        ui_tree=UiElementNode(
            name="App",
            control_type="WindowControl",
            automation_id="",
            class_name="",
            enabled=True,
            visible=True,
        ),
        ui_elements_flat=(),
    )
    mock_capture.return_value = snapshot

    from app.core.computer_control.action_executor import ActionExecutor

    result = ActionExecutor().execute(
        ComputerAction(
            action=ActionType.CLICK_ELEMENT,
            parameters={"selector": {"name": "Save", "control_type": "Button"}},
        )
    )

    assert result.success is False
    assert "Semantic UI discovery" in result.message


def _save_button_snapshot() -> ObservationSnapshot:
    save_button = UiElementNode(
        name="Save",
        control_type="ButtonControl",
        automation_id="",
        class_name="Button",
        enabled=True,
        visible=True,
        depth=1,
    )
    root = UiElementNode(
        name="Untitled - Notepad",
        control_type="WindowControl",
        automation_id="",
        class_name="Notepad",
        enabled=True,
        visible=True,
        children=(save_button,),
    )
    return ObservationSnapshot(
        foreground=WindowInfo(
            hwnd=1,
            title="Untitled - Notepad",
            process_name="notepad.exe",
            is_foreground=True,
        ),
        ui_tree=root,
        ui_elements_flat=root.iter_flat(),
        summary="Save button visible",
    )


def test_goal_executor_captures_initial_observation() -> None:
    observation = MagicMock()
    observation.capture.return_value = ObservationSnapshot(summary="initial")
    goal_executor = GoalExecutor(
        action_executor=MagicMock(),
        observation_service=observation,
    )
    goal_executor._executor.execute.return_value = ActionResult(success=True, message="ok")

    plan = GoalPlan(
        user_goal="test",
        actions=(ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1}),),
    )
    result = goal_executor.execute(plan)

    assert result.success is True
    assert observation.capture.call_count >= 2
    assert result.evidence["initial_observation_summary"] == "initial"


def test_goal_executor_passes_fresh_observation_to_semantic_action() -> None:
    pre_snapshot = _save_button_snapshot()
    post_snapshot = ObservationSnapshot(summary="after click")
    observation = MagicMock()
    observation.capture.side_effect = [
        ObservationSnapshot(summary="initial"),
        pre_snapshot,
        post_snapshot,
    ]
    executor = MagicMock()
    executor.execute.return_value = ActionResult(
        success=True,
        message="clicked",
        evidence={"discovered_element": {"name": "Save"}},
    )
    goal_executor = GoalExecutor(action_executor=executor, observation_service=observation)
    plan = GoalPlan(
        user_goal="Click Save",
        actions=(
            ComputerAction(
                action=ActionType.CLICK_ELEMENT,
                parameters={"selector": {"name": "Save", "control_type": "Button"}},
            ),
        ),
    )

    result = goal_executor.execute(plan)

    assert result.success is True
    executor.execute.assert_called_once()
    _, kwargs = executor.execute.call_args
    assert kwargs["observation"] is pre_snapshot


def test_goal_executor_records_pre_and_post_summaries() -> None:
    pre_snapshot = _save_button_snapshot()
    post_snapshot = ObservationSnapshot(summary="post-action")
    observation = MagicMock()
    observation.capture.side_effect = [
        ObservationSnapshot(summary="initial"),
        pre_snapshot,
        post_snapshot,
    ]
    executor = MagicMock()
    executor.execute.return_value = ActionResult(
        success=True,
        message="clicked",
        evidence={"discovered_element": {"name": "Save"}},
    )
    goal_executor = GoalExecutor(action_executor=executor, observation_service=observation)
    plan = GoalPlan(
        user_goal="Click Save",
        actions=(
            ComputerAction(
                action=ActionType.CLICK_ELEMENT,
                parameters={"selector": {"name": "Save", "control_type": "Button"}},
            ),
        ),
    )

    result = goal_executor.execute(plan)

    step = result.steps[0]
    assert step.pre_observation_summary == "Save button visible"
    assert step.post_observation_summary == "post-action"


def test_goal_executor_verifier_receives_post_action_observation() -> None:
    pre_snapshot = _save_button_snapshot()
    post_snapshot = ObservationSnapshot(summary="verified-post")
    observation = MagicMock()
    observation.capture.side_effect = [
        ObservationSnapshot(summary="initial"),
        pre_snapshot,
        post_snapshot,
    ]
    executor = MagicMock()
    executor.execute.return_value = ActionResult(
        success=True,
        message="clicked",
        evidence={"discovered_element": {"name": "Save"}},
    )
    verifier = MagicMock()
    verifier.verify.return_value = True
    goal_executor = GoalExecutor(
        action_executor=executor,
        observation_service=observation,
        verifier=verifier,
    )
    plan = GoalPlan(
        user_goal="Click Save",
        actions=(
            ComputerAction(
                action=ActionType.CLICK_ELEMENT,
                parameters={"selector": {"name": "Save", "control_type": "Button"}},
            ),
        ),
    )

    goal_executor.execute(plan)

    _, _, passed_observation = verifier.verify.call_args[0]
    assert passed_observation is post_snapshot


def test_goal_executor_collector_failure_does_not_crash_non_ui_action() -> None:
    observation = MagicMock()
    partial = ObservationSnapshot(
        summary="partial",
        collector_failures=("uia_collector: timeout",),
    )
    observation.capture.side_effect = [partial, partial, partial]
    executor = MagicMock()
    executor.execute.return_value = ActionResult(success=True, message="wait done")
    goal_executor = GoalExecutor(action_executor=executor, observation_service=observation)
    plan = GoalPlan(
        user_goal="wait",
        actions=(ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1}),),
    )

    result = goal_executor.execute(plan)

    assert result.success is True


def test_goal_executor_fails_when_ui_observation_unavailable() -> None:
    observation = MagicMock()
    observation.capture.side_effect = [
        ObservationSnapshot(summary="initial"),
        ObservationSnapshot(summary="", collector_failures=("uia_collector: failed",)),
    ]
    goal_executor = GoalExecutor(action_executor=MagicMock(), observation_service=observation)
    plan = GoalPlan(
        user_goal="Click Save",
        actions=(
            ComputerAction(
                action=ActionType.CLICK_ELEMENT,
                parameters={"selector": {"name": "Save", "control_type": "Button"}},
            ),
        ),
    )

    result = goal_executor.execute(plan)

    assert result.success is False
    assert "Pre-action observation unavailable" in result.api_message


def test_goal_executor_stops_on_verification_failure_without_replan() -> None:
    observation = MagicMock()
    observation.capture.side_effect = [
        ObservationSnapshot(summary="initial"),
        _save_button_snapshot(),
        ObservationSnapshot(summary="post"),
    ]
    executor = MagicMock()
    executor.execute.return_value = ActionResult(
        success=True,
        message="clicked",
        evidence={"discovered_element": {"name": "Save"}},
    )
    verifier = MagicMock()
    verifier.verify.return_value = False
    goal_executor = GoalExecutor(
        action_executor=executor,
        observation_service=observation,
        verifier=verifier,
    )
    plan = GoalPlan(
        user_goal="Click Save",
        actions=(
            ComputerAction(
                action=ActionType.CLICK_ELEMENT,
                parameters={"selector": {"name": "Save", "control_type": "Button"}},
            ),
            ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1}),
        ),
    )

    result = goal_executor.execute(plan)

    assert result.success is False
    assert executor.execute.call_count == 1


def test_action_executor_does_not_reuse_stale_observation_when_fresh_provided() -> None:
    stale = ObservationSnapshot(summary="stale", ui_elements_flat=())
    fresh = _save_button_snapshot()
    executor = MagicMock()
    executor.execute.return_value = ActionResult(
        success=True,
        message="clicked",
        evidence={"discovered_element": {"name": "Save"}},
    )

    with patch("app.core.computer_control.uia_controller.UiaController.click_element") as mock_click:
        mock_click.return_value = ActionResult(
            success=True,
            message="Element click succeeded.",
            evidence={"element_name": "Save"},
        )
        from app.core.computer_control.action_executor import ActionExecutor

        action_executor = ActionExecutor()
        failed = action_executor.execute(
            ComputerAction(
                action=ActionType.CLICK_ELEMENT,
                parameters={"selector": {"name": "Save", "control_type": "Button"}},
            ),
            observation=stale,
        )
        success = action_executor.execute(
            ComputerAction(
                action=ActionType.CLICK_ELEMENT,
                parameters={"selector": {"name": "Save", "control_type": "Button"}},
            ),
            observation=fresh,
        )

    assert failed.success is False
    assert success.success is True


def test_goal_executor_updates_computer_context_after_verified_action() -> None:
    context_engine = ContextEngine(session_id="goal-context-update")
    executor = MagicMock()
    executor.execute.return_value = ActionResult(
        success=True,
        message="Opened D:\\",
        evidence={"path": "D:\\"},
    )
    observation = MagicMock()
    observation.capture.return_value = ObservationSnapshot(
        foreground=WindowInfo(
            hwnd=1,
            title="D:",
            process_name="explorer.exe",
            is_foreground=True,
        ),
        summary="Explorer on D:",
    )
    goal_executor = GoalExecutor(
        action_executor=executor,
        observation_service=observation,
        context_engine=context_engine,
    )
    plan = GoalPlan(
        user_goal="Open D drive",
        actions=(
            ComputerAction(
                action=ActionType.NAVIGATE_PATH,
                parameters={"drive": "D:"},
            ),
        ),
    )

    result = goal_executor.execute(plan)

    assert result.success is True
    computer = context_engine.get_context().computer
    assert computer is not None
    assert computer.active_application == "explorer.exe"
    assert computer.last_action == "navigate_path"
    assert computer.last_action_result == "verified"


def test_goal_executor_records_failed_action_in_computer_context() -> None:
    context_engine = ContextEngine(session_id="goal-context-failure")
    executor = MagicMock()
    executor.execute.return_value = ActionResult(success=False, message="Failed.")
    observation = MagicMock()
    observation.capture.return_value = ObservationSnapshot(
        foreground=WindowInfo(
            hwnd=1,
            title="D:",
            process_name="explorer.exe",
            is_foreground=True,
        ),
        summary="Explorer foreground",
    )
    goal_executor = GoalExecutor(
        action_executor=executor,
        observation_service=observation,
        context_engine=context_engine,
    )
    plan = GoalPlan(
        user_goal="Select missing folder",
        actions=(
            ComputerAction(
                action=ActionType.SELECT_ELEMENT,
                parameters={"selector": {"name": "Missing", "control_type": "ListItem"}},
            ),
        ),
    )

    result = goal_executor.execute(plan)

    assert result.success is False
    computer = context_engine.get_context().computer
    assert computer is not None
    assert computer.last_action_result == "failed"
    goal = context_engine.get_context().active_goal
    assert goal is not None
    assert goal.goal_status == "failed"


@patch("app.core.computer_control.action_executor.ActionExecutor.execute")
def test_command_service_clears_active_goal_after_success(mock_execute) -> None:
    mock_execute.return_value = ActionResult(
        success=True,
        message="Opened D:\\",
        evidence={"path": "D:\\"},
    )
    context_engine = ContextEngine(session_id="goal-clear-success")
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = json.dumps(
        {
            "intents": [
                {
                    "canonical_command": "",
                    "confidence": 0.95,
                    "parameters": {},
                    "referent": None,
                    "mode": "goal",
                    "clarification_message": None,
                    "response_message": "Done.",
                    "user_goal": "Open D drive",
                    "goal_actions": [
                        {
                            "action": "navigate_path",
                            "parameters": {"drive": "D:"},
                            "expected": {"path": "D:\\"},
                            "description": "Open D drive",
                        }
                    ],
                }
            ]
        }
    )
    resolver = FallbackIntentResolver(
        primary=AiIntentResolver(provider=provider),
        fallback=MagicMock(),
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        service = get_command_service()
        service._context_engine = context_engine
        service._intent_resolver = resolver
        service._tts_service = TTSService(synthesizer=MagicMock())

        response = service.execute(CommandRequest(command="D drive kholo"))

    assert response.status == "success"
    assert context_engine.get_context().active_goal is None

