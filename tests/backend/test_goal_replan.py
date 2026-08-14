"""Tests for bounded goal replanning (Phase 2E)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

from app.core.computer_control.models import ActionResult, ActionType, ComputerAction
from app.core.context.context_engine import ContextEngine
from app.core.goal.goal_executor import GoalExecutor
from app.core.goal.goal_planner import GoalPlan
from app.core.goal.models import GoalStepRecord, ReplanRequest, ReplanResult
from app.core.goal.planning_provider import GeminiGoalReplanProvider, StaticReplanProvider
from app.core.goal.replan_policy import ReplanPolicy
from app.core.goal.replan_prompt_builder import build_goal_replan_prompt
from app.core.observation.models import ObservationSnapshot, UiElementNode, WindowInfo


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
        depth=0,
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
        summary="Notepad with Save button",
    )


def _build_failed_click_plan(*, include_wait: bool = True) -> GoalPlan:
    actions: list[ComputerAction] = [
        ComputerAction(
            action=ActionType.CLICK_ELEMENT,
            parameters={"selector": {"name": "StaleSave", "control_type": "Button"}},
        )
    ]
    if include_wait:
        actions.append(ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1}))
    return GoalPlan(user_goal="Click Save", actions=tuple(actions))


def test_replan_policy_blocks_when_budget_exhausted() -> None:
    policy = ReplanPolicy(max_replan_attempts=2)
    assert policy.can_replan(replan_count=0, total_actions_executed=1, elapsed_seconds=1.0)
    assert not policy.can_replan(replan_count=2, total_actions_executed=1, elapsed_seconds=1.0)


def test_replan_policy_rejects_too_many_recovery_actions() -> None:
    policy = ReplanPolicy(max_actions_per_replan=2)
    actions = (
        ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1}),
        ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1}),
        ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1}),
    )
    assert policy.validate_replanned_actions(actions) is not None


def test_replan_prompt_includes_failure_and_observation() -> None:
    failed_action = ComputerAction(
        action=ActionType.CLICK_ELEMENT,
        parameters={"selector": {"name": "StaleSave", "control_type": "Button"}},
    )
    failed_step = GoalStepRecord(
        action="click_element",
        description="Click stale Save",
        success=True,
        verified=False,
        message="verification failed",
    )
    request = ReplanRequest(
        user_goal="Click Save",
        failed_action=failed_action,
        failed_step=failed_step,
        observation=_save_button_snapshot(),
        completed_steps=(failed_step,),
        remaining_actions=(),
        replan_attempt=1,
    )

    prompt = build_goal_replan_prompt(request)
    assert "StaleSave" in prompt
    assert "Notepad with Save button" in prompt
    assert "goal_actions" in prompt


def test_goal_executor_recovers_via_static_replan_provider() -> None:
    observation = MagicMock()
    observation.capture.side_effect = [
        ObservationSnapshot(summary="initial"),
        _save_button_snapshot(),
        ObservationSnapshot(summary="post-fail"),
        _save_button_snapshot(),
        ObservationSnapshot(summary="post-recover"),
    ]
    executor = MagicMock()
    executor.execute.side_effect = [
        ActionResult(
            success=True,
            message="clicked stale",
            evidence={"discovered_element": {"name": "StaleSave"}},
        ),
        ActionResult(
            success=True,
            message="clicked save",
            evidence={"discovered_element": {"name": "Save"}},
        ),
    ]
    verifier = MagicMock()
    verifier.verify.side_effect = [False, True]

    replan_provider = StaticReplanProvider(
        responses={
            1: ReplanResult(
                actions=(
                    ComputerAction(
                        action=ActionType.CLICK_ELEMENT,
                        parameters={"selector": {"name": "Save", "control_type": "Button"}},
                    ),
                ),
                rationale="Retry with exact Save selector",
            )
        }
    )

    goal_executor = GoalExecutor(
        action_executor=executor,
        observation_service=observation,
        verifier=verifier,
        planning_provider=replan_provider,
        replan_policy=ReplanPolicy(max_replan_attempts=2),
    )

    result = goal_executor.execute(_build_failed_click_plan(include_wait=False))

    assert result.success is True
    assert executor.execute.call_count == 2
    assert len(replan_provider.calls) == 1
    assert result.evidence["replan_count"] == 1
    assert result.steps[-1].source == "replan"
    assert result.steps[-1].replan_attempt == 1


def test_goal_executor_stops_after_replan_budget_exhausted() -> None:
    observation = MagicMock()
    observation.capture.side_effect = [
        ObservationSnapshot(summary="initial"),
        _save_button_snapshot(),
        ObservationSnapshot(summary="post-fail"),
        _save_button_snapshot(),
        ObservationSnapshot(summary="post-replan-fail"),
    ]
    executor = MagicMock()
    executor.execute.side_effect = [
        ActionResult(success=True, message="stale", evidence={"discovered_element": {"name": "StaleSave"}}),
        ActionResult(success=True, message="still stale", evidence={"discovered_element": {"name": "StaleSave"}}),
    ]
    verifier = MagicMock()
    verifier.verify.return_value = False

    recovery_action = ComputerAction(
        action=ActionType.CLICK_ELEMENT,
        parameters={"selector": {"name": "Save", "control_type": "Button"}},
    )
    replan_provider = StaticReplanProvider(
        responses={
            1: ReplanResult(actions=(recovery_action,), rationale="retry"),
            2: ReplanResult(actions=(recovery_action,), rationale="retry again"),
        }
    )

    goal_executor = GoalExecutor(
        action_executor=executor,
        observation_service=observation,
        verifier=verifier,
        planning_provider=replan_provider,
        replan_policy=ReplanPolicy(max_replan_attempts=1),
    )

    result = goal_executor.execute(_build_failed_click_plan(include_wait=False))

    assert result.success is False
    assert executor.execute.call_count == 2
    assert len(replan_provider.calls) == 1
    assert result.evidence["replan_count"] == 1


def test_goal_executor_rejects_invalid_replan_actions() -> None:
    observation = MagicMock()
    observation.capture.side_effect = [
        ObservationSnapshot(summary="initial"),
        _save_button_snapshot(),
        ObservationSnapshot(summary="post-fail"),
    ]
    executor = MagicMock()
    executor.execute.return_value = ActionResult(
        success=True,
        message="clicked stale",
        evidence={"discovered_element": {"name": "StaleSave"}},
    )
    verifier = MagicMock()
    verifier.verify.return_value = False

    replan_provider = StaticReplanProvider(
        responses={
            1: ReplanResult(
                actions=(
                    ComputerAction(
                        action=ActionType.LAUNCH_APPLICATION,
                        parameters={"shell": "calc.exe"},
                    ),
                ),
            )
        }
    )

    goal_executor = GoalExecutor(
        action_executor=executor,
        observation_service=observation,
        verifier=verifier,
        planning_provider=replan_provider,
        replan_policy=ReplanPolicy(max_replan_attempts=2),
    )

    result = goal_executor.execute(_build_failed_click_plan(include_wait=False))

    assert result.success is False
    assert executor.execute.call_count == 1


def test_gemini_replan_provider_parses_valid_json() -> None:
    provider = GeminiGoalReplanProvider(api_key="test-key", model="test-model")
    payload = json.dumps(
        {
            "rationale": "Retry with exact Save selector",
            "goal_actions": [
                {
                    "action": "click_element",
                    "parameters": {
                        "selector": {
                            "name": "Save",
                            "control_type": "Button",
                            "match_mode": "exact",
                        }
                    },
                    "expected": {},
                    "description": "Click Save",
                }
            ],
        }
    )

    result = provider._parse_and_validate(payload)

    assert result.error is None
    assert len(result.actions) == 1
    assert result.actions[0].action == ActionType.CLICK_ELEMENT


def test_gemini_replan_provider_rejects_forbidden_shell_action() -> None:
    provider = GeminiGoalReplanProvider(api_key="test-key", model="test-model")
    payload = json.dumps(
        {
            "rationale": "bad",
            "goal_actions": [
                {
                    "action": "launch_application",
                    "parameters": {"shell": "powershell.exe"},
                }
            ],
        }
    )

    result = provider._parse_and_validate(payload)

    assert result.actions == ()
    assert result.error is not None


def test_replan_updates_computer_context_after_recovery() -> None:
    context_engine = ContextEngine(session_id="replan-context")
    observation = MagicMock()
    observation.capture.side_effect = [
        ObservationSnapshot(summary="initial"),
        ObservationSnapshot(
            foreground=WindowInfo(
                hwnd=1,
                title="Untitled - Notepad",
                process_name="notepad.exe",
                is_foreground=True,
            ),
            summary="Notepad foreground",
        ),
        ObservationSnapshot(summary="post-fail"),
        ObservationSnapshot(
            foreground=WindowInfo(
                hwnd=1,
                title="Untitled - Notepad",
                process_name="notepad.exe",
                is_foreground=True,
            ),
            summary="Notepad foreground",
        ),
    ]
    executor = MagicMock()
    executor.execute.side_effect = [
        ActionResult(success=False, message="Element not found."),
        ActionResult(
            success=True,
            message="typed",
            evidence={"text_length": 14},
        ),
    ]
    verifier = MagicMock()
    verifier.verify.side_effect = [False, True]

    replan_provider = StaticReplanProvider(
        responses={
            1: ReplanResult(
                actions=(
                    ComputerAction(
                        action=ActionType.TYPE_TEXT,
                        parameters={"text": "Hello Gurubhai"},
                    ),
                ),
                rationale="Type directly instead of clicking missing button",
            )
        }
    )

    goal_executor = GoalExecutor(
        action_executor=executor,
        observation_service=observation,
        verifier=verifier,
        context_engine=context_engine,
        planning_provider=replan_provider,
    )
    plan = GoalPlan(
        user_goal="Write greeting",
        actions=(
            ComputerAction(
                action=ActionType.CLICK_ELEMENT,
                parameters={"selector": {"name": "Missing", "control_type": "Button"}},
            ),
        ),
    )

    result = goal_executor.execute(plan)

    assert result.success is True
    computer = context_engine.get_context().computer
    assert computer is not None
    assert computer.last_action == "type_text"
    assert computer.last_action_result == "verified"
