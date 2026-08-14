"""Protocols for task planning and execution."""

from __future__ import annotations

from typing import Protocol

from app.core.context.models import SessionContext
from app.core.intent.models import ResolvedIntent
from app.core.task.models import Task, TaskExecutionResult, TaskPlanResult, TaskStep


class TaskPlannerProtocol(Protocol):
    """Builds validated tasks from resolved executable intents."""

    def plan(
        self,
        user_goal: str,
        intents: list[ResolvedIntent],
        *,
        context: SessionContext,
        known_commands: list[str],
    ) -> TaskPlanResult:
        """Return a task plan or a planning error."""


class TaskExecutorProtocol(Protocol):
    """Runs task steps sequentially through the command engine."""

    def execute(self, task: Task) -> TaskExecutionResult:
        """Execute all required steps and return the final task outcome."""


class StepVerifierProtocol(Protocol):
    """Verifies that a step truly completed."""

    def verify(
        self,
        step: TaskStep,
        *,
        plugin: str,
        status: str,
        message: str,
        verified: bool = True,
        evidence: dict | None = None,
    ) -> bool:
        """Return True when the step outcome satisfies verification requirements."""
