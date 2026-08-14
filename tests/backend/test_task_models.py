"""Tests for task data models."""

from __future__ import annotations

from app.core.task.models import (
    TASK_FAILURE_SPEECH,
    TASK_SUCCESS_SPEECH,
    Task,
    TaskStep,
    VerificationSpec,
)


def test_task_success_and_failure_speech_are_fixed_phrases() -> None:
    assert TASK_SUCCESS_SPEECH == "हो गया गुरुभाई।"
    assert TASK_FAILURE_SPEECH == "सॉरी गुरुभाई, मुझसे नहीं होगा।"


def test_task_step_preserves_parameters_and_dependencies() -> None:
    step = TaskStep(
        id="step-1",
        kind="execute",
        canonical_command="open notepad",
        parameters={"source": "gemini"},
        referent="notepad",
        depends_on=(),
        status="pending",
        verification=VerificationSpec(kind="plugin_result"),
    )

    assert step.parameters == {"source": "gemini"}
    assert step.referent == "notepad"
    assert step.verification.kind == "plugin_result"


def test_task_tracks_goal_and_step_order() -> None:
    task = Task(
        id="task-1",
        user_goal="open notepad then open calculator",
        steps=(
            TaskStep(
                id="step-1",
                kind="execute",
                canonical_command="open notepad",
                parameters={},
                referent=None,
                depends_on=(),
                status="pending",
                verification=VerificationSpec(),
            ),
            TaskStep(
                id="step-2",
                kind="execute",
                canonical_command="open calculator",
                parameters={},
                referent=None,
                depends_on=("step-1",),
                status="pending",
                verification=VerificationSpec(),
            ),
        ),
        status="planned",
        current_step_index=0,
        created_from="intent_resolution",
    )

    assert task.user_goal.startswith("open notepad")
    assert len(task.steps) == 2
    assert task.steps[1].depends_on == ("step-1",)
