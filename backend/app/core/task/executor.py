"""Sequential task execution through the existing command engine."""

from __future__ import annotations

from dataclasses import replace

from app.core.command_engine.command_engine import CommandEngine, CommandExecutionResult
from app.core.command_engine.parser import CommandParseError
from app.core.command_engine.registry import CommandNotSupportedError
from app.core.nlp.protocol import LanguageProcessor
from app.core.task.models import (
    TASK_FAILURE_SPEECH,
    TASK_SUCCESS_SPEECH,
    Task,
    TaskExecutionResult,
    TaskStep,
)
from app.core.task.protocol import StepVerifierProtocol


class TaskExecutor:
    """Execute task steps sequentially with binary success/failure semantics."""

    def __init__(
        self,
        *,
        command_engine: CommandEngine,
        language_processor: LanguageProcessor,
        step_verifier: StepVerifierProtocol | None = None,
    ) -> None:
        self._command_engine = command_engine
        self._language_processor = language_processor
        if step_verifier is None:
            from app.core.task.verifier import PluginResultVerifier

            step_verifier = PluginResultVerifier()
        self._step_verifier = step_verifier

    def execute(self, task: Task) -> TaskExecutionResult:
        updated_steps: list[TaskStep] = []
        current_task = replace(task, status="running")

        for index, step in enumerate(task.steps):
            running_step = replace(step, status="running")
            updated_steps.append(running_step)
            current_task = replace(current_task, current_step_index=index)

            normalized_command: str | None = None
            try:
                normalized_command = self._language_processor.process(step.canonical_command)
                result = self._command_engine.execute(
                    normalized_command,
                    parameters=step.parameters,
                )
            except (CommandParseError, CommandNotSupportedError) as exc:
                result = CommandExecutionResult(
                    plugin="None",
                    status="error",
                    message=str(exc),
                    verified=False,
                )

            verified = self._step_verifier.verify(
                running_step,
                plugin=result.plugin,
                status=result.status,
                message=result.message,
                verified=result.verified,
                evidence=result.evidence,
            )

            if not verified:
                failed_step = replace(
                    running_step,
                    status="failed",
                    normalized_command=normalized_command,
                    plugin=result.plugin,
                    message=result.message,
                )
                updated_steps[-1] = failed_step
                for pending_step in task.steps[index + 1 :]:
                    updated_steps.append(replace(pending_step, status="pending"))
                failed_task = replace(
                    current_task,
                    steps=tuple(updated_steps),
                    status="failed",
                    current_step_index=index,
                )
                return self._build_result(failed_task, success=False)

            succeeded_step = replace(
                running_step,
                status="succeeded",
                normalized_command=normalized_command,
                plugin=result.plugin,
                message=result.message,
            )
            updated_steps[-1] = succeeded_step

        succeeded_task = replace(
            current_task,
            steps=tuple(updated_steps),
            status="succeeded",
            current_step_index=max(len(updated_steps) - 1, 0),
        )
        return self._build_result(succeeded_task, success=True)

    def _build_result(self, task: Task, *, success: bool) -> TaskExecutionResult:
        spoken_message = TASK_SUCCESS_SPEECH if success else TASK_FAILURE_SPEECH
        step_messages = [
            step.message for step in task.steps if step.message and step.status == "succeeded"
        ]
        if success and step_messages:
            api_message = "; ".join(step_messages)
        elif not success:
            failed_step = next(
                (step for step in task.steps if step.status == "failed"),
                None,
            )
            api_message = failed_step.message if failed_step and failed_step.message else spoken_message
        else:
            api_message = spoken_message

        if len(task.steps) == 1 and task.steps[0].plugin:
            plugin = task.steps[0].plugin
        elif len(task.steps) > 1:
            plugin = "Task"
        else:
            plugin = "Task"

        return TaskExecutionResult(
            task=task,
            spoken_message=spoken_message,
            api_message=api_message,
            plugin=plugin,
            status="success" if success else "error",
            results=task.steps,
        )
