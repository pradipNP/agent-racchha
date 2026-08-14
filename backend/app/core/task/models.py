"""Data models for multi-step computer-control tasks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

TaskStatus = Literal[
    "planned",
    "running",
    "waiting_clarification",
    "succeeded",
    "failed",
    "cancelled",
]

StepStatus = Literal[
    "pending",
    "running",
    "succeeded",
    "failed",
    "skipped",
    "unsupported",
]

TASK_SUCCESS_SPEECH = "हो गया गुरुभाई।"
TASK_FAILURE_SPEECH = "सॉरी गुरुभाई, मुझसे नहीं होगा।"


@dataclass(frozen=True, slots=True)
class VerificationSpec:
    """Describes how a step outcome should be verified."""

    kind: str = "plugin_result"
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class TaskStep:
    """One executable step within a task."""

    id: str
    kind: str
    canonical_command: str
    parameters: dict[str, Any]
    referent: str | None
    depends_on: tuple[str, ...]
    status: StepStatus
    verification: VerificationSpec
    normalized_command: str | None = None
    plugin: str | None = None
    message: str | None = None


@dataclass(frozen=True, slots=True)
class Task:
    """A validated multi-step computer-control workflow."""

    id: str
    user_goal: str
    steps: tuple[TaskStep, ...]
    status: TaskStatus
    current_step_index: int
    created_from: str


@dataclass(frozen=True, slots=True)
class TaskPlanResult:
    """Outcome from planning executable intents into a task."""

    task: Task | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class TaskExecutionResult:
    """Outcome from executing a task through the command engine."""

    task: Task
    spoken_message: str
    api_message: str
    plugin: str
    status: str
    results: tuple[TaskStep, ...] = ()
