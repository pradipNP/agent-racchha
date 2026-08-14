"""Bounded replan eligibility and budget policy."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.computer_control.models import ActionResult, ComputerAction
from app.core.computer_control.safety_policy import (
    DEFAULT_GOAL_TIMEOUT_SECONDS,
    MAX_ACTIONS_PER_GOAL,
    MAX_ACTIONS_PER_REPLAN,
    MAX_REPLAN_ATTEMPTS,
)
from app.core.config import settings
from app.core.goal.models import GoalStepRecord, failure_reason


@dataclass(frozen=True, slots=True)
class ReplanPolicy:
    """Decide when GoalExecutor may request a recovery replan."""

    max_replan_attempts: int = MAX_REPLAN_ATTEMPTS
    max_actions_per_replan: int = MAX_ACTIONS_PER_REPLAN
    max_actions_per_goal: int = MAX_ACTIONS_PER_GOAL
    goal_timeout_seconds: float = DEFAULT_GOAL_TIMEOUT_SECONDS

    @classmethod
    def from_settings(cls) -> ReplanPolicy:
        return cls(
            max_replan_attempts=settings.goal_max_replan_attempts,
            max_actions_per_replan=settings.goal_max_actions_per_replan,
        )

    def is_replannable_failure(
        self,
        *,
        action: ComputerAction,
        result: ActionResult,
        verified: bool,
        record: GoalStepRecord,
    ) -> bool:
        if result.success and verified:
            return False
        _ = action
        _ = record
        return True

    def can_replan(
        self,
        *,
        replan_count: int,
        total_actions_executed: int,
        elapsed_seconds: float,
    ) -> bool:
        if replan_count >= self.max_replan_attempts:
            return False
        if total_actions_executed >= self.max_actions_per_goal:
            return False
        if elapsed_seconds >= self.goal_timeout_seconds:
            return False
        return True

    def validate_replanned_actions(self, actions: tuple[ComputerAction, ...]) -> str | None:
        if not actions:
            return "Replan returned no actions."
        if len(actions) > self.max_actions_per_replan:
            return (
                f"Replan returned {len(actions)} actions; "
                f"maximum is {self.max_actions_per_replan}."
            )
        return None

    def build_failure_reason(
        self,
        *,
        result: ActionResult,
        verified: bool,
    ) -> str:
        return failure_reason(success=result.success, verified=verified, message=result.message)
