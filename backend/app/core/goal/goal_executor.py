"""Execute validated goal plans on the Windows computer."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.computer_control.action_executor import ActionExecutor
from app.core.computer_control.action_validator import ActionValidationError, validate_goal_actions
from app.core.computer_control.models import ActionResult, ComputerAction
from app.core.computer_control.safety_policy import (
    DEFAULT_ACTION_TIMEOUT_SECONDS,
    DEFAULT_GOAL_TIMEOUT_SECONDS,
    MAX_ACTIONS_PER_GOAL,
)
from app.core.context.context_engine import ContextEngine
from app.core.goal.goal_planner import GoalPlan
from app.core.goal.models import (
    GoalState,
    GoalStepRecord,
    ReplanAttempt,
    ReplanRequest,
    observation_is_completely_unavailable,
    observation_is_unusable_for_ui,
    requires_fresh_observation,
    step_evidence,
)
from app.core.goal.planning_provider import PlanningProvider
from app.core.goal.replan_policy import ReplanPolicy
from app.core.goal.verifier import GoalActionVerifier
from app.core.logger.logger import get_logger
from app.core.observation.models import ObservationSnapshot
from app.core.observation.service import ObservationService
from app.core.task.models import TASK_FAILURE_SPEECH, TASK_SUCCESS_SPEECH


@dataclass(frozen=True, slots=True)
class GoalExecutionResult:
    """Outcome of executing a validated goal plan."""

    success: bool
    spoken_message: str
    api_message: str
    status: str
    plugin: str = "GoalExecutor"
    steps: tuple[GoalStepRecord, ...] = field(default_factory=tuple)
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class _StepOutcome:
    record: GoalStepRecord
    post_observation: ObservationSnapshot
    result: ActionResult
    verified: bool


@dataclass(frozen=True, slots=True)
class _StepRunResult:
    outcome: _StepOutcome | None = None
    error_message: str | None = None


class GoalExecutor:
    """Execute goal plans with observe-act-observe loops, verification, and bounded replan."""

    def __init__(
        self,
        *,
        action_executor: ActionExecutor | None = None,
        observation_service: ObservationService | None = None,
        verifier: GoalActionVerifier | None = None,
        context_engine: ContextEngine | None = None,
        planning_provider: PlanningProvider | None = None,
        replan_policy: ReplanPolicy | None = None,
        action_timeout_seconds: float = DEFAULT_ACTION_TIMEOUT_SECONDS,
        goal_timeout_seconds: float = DEFAULT_GOAL_TIMEOUT_SECONDS,
    ) -> None:
        self._logger = get_logger(__name__)
        self._executor = action_executor or ActionExecutor()
        self._observation = observation_service or ObservationService()
        self._verifier = verifier or GoalActionVerifier()
        self._context_engine = context_engine
        self._planning_provider = planning_provider
        self._replan_policy = replan_policy or ReplanPolicy.from_settings()
        self._action_timeout = action_timeout_seconds
        self._goal_timeout = goal_timeout_seconds
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def execute(
        self,
        plan: GoalPlan,
        *,
        response_message: str | None = None,
        context_engine: ContextEngine | None = None,
    ) -> GoalExecutionResult:
        self._cancelled = False
        started = time.monotonic()
        records: list[GoalStepRecord] = []
        state = GoalState()
        session_context = context_engine or self._context_engine
        pending_actions: list[ComputerAction] = list(plan.actions)
        step_source = "initial"
        current_replan_attempt: int | None = None

        try:
            state.initial_observation = self._capture_observation(include_tree=True)
        except Exception as exc:
            return self._failure(plan, records, state, f"Initial observation failed: {exc}")

        while pending_actions:
            if self._cancelled:
                return self._failure(plan, records, state, "Goal execution was cancelled.")

            elapsed = time.monotonic() - started
            if elapsed >= self._goal_timeout:
                return self._failure(plan, records, state, "Goal execution timed out.")

            if state.total_actions_executed >= MAX_ACTIONS_PER_GOAL:
                return self._failure(plan, records, state, "Goal exceeded maximum action count.")

            action = pending_actions.pop(0)
            step_run = self._run_step(
                action,
                state=state,
                replan_attempt=current_replan_attempt,
                source=step_source,
            )
            if step_run.outcome is None:
                return self._failure(
                    plan,
                    records,
                    state,
                    step_run.error_message or "Goal step execution failed.",
                )

            step_outcome = step_run.outcome

            records.append(step_outcome.record)
            state.total_actions_executed += 1
            self._update_session_context(
                session_context,
                plan=plan,
                observation=step_outcome.post_observation,
                action=action,
                result=step_outcome.result,
                verified=step_outcome.verified,
                completed_steps=len(records),
                total_steps=max(len(plan.actions), len(records) + len(pending_actions)),
            )

            self._logger.info(
                "Goal action %s success=%s verified=%s source=%s replan=%s message=%s",
                action.action,
                step_outcome.result.success,
                step_outcome.verified,
                step_source,
                current_replan_attempt,
                step_outcome.result.message,
            )

            if step_outcome.result.success and step_outcome.verified:
                continue

            if not self._maybe_replan(
                plan=plan,
                state=state,
                records=records,
                failed_action=action,
                failed_step=step_outcome.record,
                observation=step_outcome.post_observation,
                pending_actions=pending_actions,
                elapsed_seconds=elapsed,
            ):
                return self._failure(
                    plan,
                    records,
                    state,
                    step_outcome.result.message or "Goal action verification failed.",
                    session_context=session_context,
                    observation=step_outcome.post_observation,
                    action=action,
                    result=step_outcome.result,
                )

            current_replan_attempt = state.replan_count
            step_source = "replan"
            pending_actions = list(state.pending_replan_actions) + pending_actions
            state.pending_replan_actions = []

        spoken = (response_message or "").strip() or TASK_SUCCESS_SPEECH
        return GoalExecutionResult(
            success=True,
            spoken_message=spoken,
            api_message=f"Completed goal: {plan.user_goal}",
            status="success",
            steps=tuple(records),
            evidence=self._success_evidence(plan, state, records),
        )

    def _run_step(
        self,
        action: ComputerAction,
        *,
        state: GoalState,
        replan_attempt: int | None,
        source: str,
    ) -> _StepRunResult:
        pre_observation: ObservationSnapshot | None = None
        if requires_fresh_observation(action):
            try:
                pre_observation = self._capture_observation(include_tree=True)
            except Exception as exc:
                return _StepRunResult(error_message=f"Pre-action observation failed: {exc}")
            if observation_is_unusable_for_ui(pre_observation):
                return _StepRunResult(
                    error_message="Pre-action observation unavailable for semantic UI action.",
                )
        elif state.last_post_observation is None and state.initial_observation is not None:
            pre_observation = state.initial_observation

        result = self._execute_action(action, observation=pre_observation)

        try:
            post_observation = self._capture_observation(include_tree=True)
        except Exception as exc:
            return _StepRunResult(error_message=f"Post-action observation failed: {exc}")

        if requires_fresh_observation(action) and observation_is_completely_unavailable(post_observation):
            return _StepRunResult(
                error_message="Post-action observation unavailable after UI action.",
            )

        verified = self._verifier.verify(action, result, post_observation)
        record = GoalStepRecord(
            action=action.action.value,
            description=action.description,
            success=result.success,
            verified=verified,
            message=result.message,
            pre_observation_summary=(pre_observation.summary if pre_observation else None),
            post_observation_summary=post_observation.summary,
            evidence=step_evidence(
                result=result,
                pre_observation=pre_observation,
                post_observation=post_observation,
            ),
            timestamp=datetime.now(UTC),
            replan_attempt=replan_attempt,
            source=source,
        )
        state.last_post_observation = post_observation
        return _StepRunResult(
            outcome=_StepOutcome(
                record=record,
                post_observation=post_observation,
                result=result,
                verified=verified,
            )
        )

    def _maybe_replan(
        self,
        *,
        plan: GoalPlan,
        state: GoalState,
        records: list[GoalStepRecord],
        failed_action: ComputerAction,
        failed_step: GoalStepRecord,
        observation: ObservationSnapshot,
        pending_actions: list[ComputerAction],
        elapsed_seconds: float,
    ) -> bool:
        if self._planning_provider is None:
            return False

        if not self._replan_policy.is_replannable_failure(
            action=failed_action,
            result=ActionResult(success=failed_step.success, message=failed_step.message),
            verified=failed_step.verified,
            record=failed_step,
        ):
            return False

        if not self._replan_policy.can_replan(
            replan_count=state.replan_count,
            total_actions_executed=state.total_actions_executed,
            elapsed_seconds=elapsed_seconds,
        ):
            self._logger.info("Replan budget exhausted; failing goal.")
            return False

        next_attempt = state.replan_count + 1
        request = ReplanRequest(
            user_goal=plan.user_goal,
            failed_action=failed_action,
            failed_step=failed_step,
            observation=observation,
            completed_steps=tuple(records),
            remaining_actions=tuple(pending_actions),
            replan_attempt=next_attempt,
        )
        session_context = self._context_engine.get_context() if self._context_engine else None
        replan_result = self._planning_provider.replan(
            request,
            session_context=session_context,
        )

        policy_error = self._replan_policy.validate_replanned_actions(replan_result.actions)
        validation_error: str | None = None
        if not policy_error and replan_result.actions:
            try:
                validate_goal_actions(list(replan_result.actions))
            except ActionValidationError as exc:
                validation_error = str(exc)

        if replan_result.error or policy_error or validation_error:
            reason = replan_result.error or policy_error or validation_error or "Replan failed."
            state.replan_attempts.append(
                ReplanAttempt(
                    attempt=next_attempt,
                    failed_action=failed_action.action.value,
                    failure_reason=self._replan_policy.build_failure_reason(
                        result=ActionResult(success=failed_step.success, message=failed_step.message),
                        verified=failed_step.verified,
                    ),
                    rationale=replan_result.rationale,
                    replacement_action_count=0,
                )
            )
            self._logger.warning("Goal replan attempt %s rejected: %s", next_attempt, reason)
            return False

        state.replan_count = next_attempt
        state.pending_replan_actions = list(replan_result.actions)
        state.replan_attempts.append(
            ReplanAttempt(
                attempt=next_attempt,
                failed_action=failed_action.action.value,
                failure_reason=self._replan_policy.build_failure_reason(
                    result=ActionResult(success=failed_step.success, message=failed_step.message),
                    verified=failed_step.verified,
                ),
                rationale=replan_result.rationale,
                replacement_action_count=len(replan_result.actions),
            )
        )
        self._logger.info(
            "Goal replan attempt %s accepted with %s recovery actions.",
            next_attempt,
            len(replan_result.actions),
        )
        return True

    def _capture_observation(self, *, include_tree: bool) -> ObservationSnapshot:
        return self._observation.capture(include_tree=include_tree)

    def _execute_action(
        self,
        action: ComputerAction,
        *,
        observation: ObservationSnapshot | None,
    ) -> ActionResult:
        started = time.monotonic()
        try:
            result = self._executor.execute(action, observation=observation)
        except Exception as exc:
            self._logger.exception("Goal action raised an exception.")
            return ActionResult(success=False, message=str(exc))

        if time.monotonic() - started > self._action_timeout:
            return ActionResult(success=False, message="Action exceeded timeout.")
        return result

    def _update_session_context(
        self,
        session_context: ContextEngine | None,
        *,
        plan: GoalPlan,
        observation: ObservationSnapshot,
        action: ComputerAction,
        result: ActionResult,
        verified: bool,
        completed_steps: int,
        total_steps: int,
    ) -> None:
        if session_context is None:
            return

        session_context.update_from_observation(
            observation,
            action=action,
            result=result,
            verified=verified,
        )
        session_context.set_active_goal(
            active_goal=plan.user_goal,
            goal_status="running",
            completed_steps=completed_steps,
            total_steps=total_steps,
        )

    def _success_evidence(
        self,
        plan: GoalPlan,
        state: GoalState,
        records: list[GoalStepRecord],
    ) -> dict[str, Any]:
        return {
            "user_goal": plan.user_goal,
            "action_count": len(records),
            "replan_count": state.replan_count,
            "replan_attempts": [
                {
                    "attempt": item.attempt,
                    "failed_action": item.failed_action,
                    "failure_reason": item.failure_reason,
                    "rationale": item.rationale,
                    "replacement_action_count": item.replacement_action_count,
                    "timestamp": item.timestamp.isoformat(),
                }
                for item in state.replan_attempts
            ],
            "initial_observation_summary": (
                state.initial_observation.summary if state.initial_observation else None
            ),
        }

    def _failure(
        self,
        plan: GoalPlan,
        records: list[GoalStepRecord],
        state: GoalState,
        message: str,
        *,
        session_context: ContextEngine | None = None,
        observation: ObservationSnapshot | None = None,
        action: ComputerAction | None = None,
        result: ActionResult | None = None,
    ) -> GoalExecutionResult:
        if session_context is not None and observation is not None:
            session_context.update_from_observation(
                observation,
                action=action,
                result=result,
                verified=False,
            )
            session_context.set_active_goal(
                active_goal=plan.user_goal,
                goal_status="failed",
                completed_steps=sum(1 for step in records if step.verified),
                total_steps=max(len(plan.actions), len(records)),
            )

        evidence = {
            "user_goal": plan.user_goal,
            "action_count": len(records),
            "replan_count": state.replan_count,
            "replan_attempts": [
                {
                    "attempt": item.attempt,
                    "failed_action": item.failed_action,
                    "failure_reason": item.failure_reason,
                    "rationale": item.rationale,
                    "replacement_action_count": item.replacement_action_count,
                    "timestamp": item.timestamp.isoformat(),
                }
                for item in state.replan_attempts
            ],
        }
        return GoalExecutionResult(
            success=False,
            spoken_message=TASK_FAILURE_SPEECH,
            api_message=message,
            status="error",
            steps=tuple(records),
            evidence=evidence,
        )
