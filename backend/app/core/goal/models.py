"""Goal execution state and step audit models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.computer_control.models import ActionResult, ActionType, ComputerAction
from app.core.observation.models import ObservationSnapshot


@dataclass(frozen=True, slots=True)
class GoalStepRecord:
    """Audit record for one executed goal action."""

    action: str
    description: str
    success: bool
    verified: bool
    message: str
    pre_observation_summary: str | None = None
    post_observation_summary: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    replan_attempt: int | None = None
    source: str = "initial"


@dataclass(frozen=True, slots=True)
class ReplanAttempt:
    """Audit record for one bounded replan cycle."""

    attempt: int
    failed_action: str
    failure_reason: str
    rationale: str | None
    replacement_action_count: int
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class GoalState:
    """Execution state for one goal run including bounded replan metadata."""

    initial_observation: ObservationSnapshot | None = None
    last_post_observation: ObservationSnapshot | None = None
    replan_attempts: list[ReplanAttempt] = field(default_factory=list)
    total_actions_executed: int = 0
    replan_count: int = 0
    pending_replan_actions: list[ComputerAction] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ReplanRequest:
    """Input payload for mid-goal recovery planning."""

    user_goal: str
    failed_action: ComputerAction
    failed_step: GoalStepRecord
    observation: ObservationSnapshot
    completed_steps: tuple[GoalStepRecord, ...]
    remaining_actions: tuple[ComputerAction, ...]
    replan_attempt: int


@dataclass(frozen=True, slots=True)
class ReplanResult:
    """Validated recovery actions from a planning provider."""

    actions: tuple[ComputerAction, ...] = field(default_factory=tuple)
    rationale: str | None = None
    error: str | None = None


@dataclass
class GoalExecutionState:
    """Execution-local observation state for one goal run."""

    initial_observation: ObservationSnapshot | None = None
    last_post_observation: ObservationSnapshot | None = None


_UI_DISCOVERY_ACTIONS = {
    ActionType.CLICK_ELEMENT,
    ActionType.DOUBLE_CLICK_ELEMENT,
    ActionType.RIGHT_CLICK_ELEMENT,
    ActionType.SELECT_ELEMENT,
}


def requires_fresh_observation(action: ComputerAction) -> bool:
    """Return True when an action must run against a freshly captured observation."""
    if action.action in _UI_DISCOVERY_ACTIONS:
        return True
    if action.action == ActionType.SCROLL and isinstance(action.parameters.get("selector"), dict):
        return True
    if action.action == ActionType.TYPE_TEXT and isinstance(action.parameters.get("selector"), dict):
        return True
    return False


def observation_is_unusable_for_ui(snapshot: ObservationSnapshot | None) -> bool:
    """Return True when a snapshot is too empty for semantic UI actions."""
    if snapshot is None:
        return True
    if snapshot.collector_failures and not snapshot.foreground and not snapshot.ui_tree:
        return True
    if not snapshot.foreground and not snapshot.ui_tree and not snapshot.ui_elements_flat:
        return True
    return False


def observation_is_completely_unavailable(snapshot: ObservationSnapshot | None) -> bool:
    """Return True when observation capture produced no usable data at all."""
    if snapshot is None:
        return True
    return (
        snapshot.foreground is None
        and snapshot.ui_tree is None
        and not snapshot.ui_elements_flat
        and not snapshot.summary
    )


def step_evidence(
    *,
    result: ActionResult,
    pre_observation: ObservationSnapshot | None,
    post_observation: ObservationSnapshot | None,
) -> dict[str, Any]:
    """Build compact per-step evidence without persisting full UI trees."""
    evidence = dict(result.evidence)
    if pre_observation is not None and pre_observation.collector_failures:
        evidence["pre_collector_failures"] = list(pre_observation.collector_failures)
    if post_observation is not None and post_observation.collector_failures:
        evidence["post_collector_failures"] = list(post_observation.collector_failures)
    return evidence


def failure_reason(*, success: bool, verified: bool, message: str) -> str:
    """Derive a compact replan failure reason from step outcome."""
    if not success:
        return message or "action_failed"
    if not verified:
        return message or "verification_failed"
    return "unknown_failure"
