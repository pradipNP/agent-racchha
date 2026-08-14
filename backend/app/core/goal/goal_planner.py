"""Build validated action plans from goal intents."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.computer_control.action_validator import ActionValidationError, parse_goal_actions
from app.core.computer_control.models import ComputerAction
from app.core.context.models import SessionContext
from app.core.intent.models import ResolvedIntent


@dataclass(frozen=True, slots=True)
class GoalPlan:
    """Validated sequence of computer actions for one user goal."""

    user_goal: str
    actions: tuple[ComputerAction, ...]


@dataclass(frozen=True, slots=True)
class GoalPlanResult:
    """Outcome of planning a goal from resolved intents."""

    plan: GoalPlan | None = None
    error: str | None = None


class GoalPlanner:
    """Convert Gemini goal intents into validated computer action plans."""

    def plan(
        self,
        user_utterance: str,
        goal_intents: list[ResolvedIntent],
        *,
        context: SessionContext | None = None,
    ) -> GoalPlanResult:
        if not goal_intents:
            return GoalPlanResult(error="No goal intents to plan.")

        _ = context

        raw_actions: list[Any] = []
        for intent in goal_intents:
            raw_actions.extend(intent.goal_actions)

        if not raw_actions:
            return GoalPlanResult(error="Goal intents did not include goal_actions.")

        try:
            actions = parse_goal_actions(raw_actions)
        except ActionValidationError as exc:
            return GoalPlanResult(error=str(exc))

        user_goal = (goal_intents[-1].user_goal or user_utterance).strip()
        return GoalPlanResult(
            plan=GoalPlan(user_goal=user_goal, actions=tuple(actions)),
        )
