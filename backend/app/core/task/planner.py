"""Plans multi-step tasks from resolved executable intents."""

from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Final

from app.core.command_engine.decomposer import CommandDecomposer
from app.core.context.models import SessionContext
from app.core.intent.models import ResolvedIntent
from app.core.nlp.protocol import LanguageProcessor
from app.core.task.models import Task, TaskPlanResult, TaskStep, VerificationSpec

_BROWSER_COMMANDS: Final[frozenset[str]] = frozenset(
    {
        "browser navigate",
        "browser search",
        "browser play result",
    }
)

_PARAMETERIZED_COMMANDS: Final[frozenset[str]] = _BROWSER_COMMANDS

_COMMAND_PARAMETER_KEYS: Final[dict[str, frozenset[str]]] = {
    "browser navigate": frozenset({"url"}),
    "browser search": frozenset({"query"}),
    "browser play result": frozenset({"rank"}),
}


class TaskPlanner:
    """Convert executable intents into a validated sequential task plan."""

    def __init__(
        self,
        *,
        language_processor: LanguageProcessor,
        command_decomposer: CommandDecomposer,
    ) -> None:
        self._language_processor = language_processor
        self._command_decomposer = command_decomposer

    def plan(
        self,
        user_goal: str,
        intents: list[ResolvedIntent],
        *,
        context: SessionContext,
        known_commands: list[str],
    ) -> TaskPlanResult:
        known = {command.lower() for command in known_commands}
        execute_intents = [intent for intent in intents if intent.mode == "execute"]
        planned_segments = self._collect_segments(execute_intents, known_commands)
        has_browser_work = any(
            segment.lower() in _BROWSER_COMMANDS for segment in planned_segments
        )

        steps: list[TaskStep] = []
        previous_step_id: str | None = None

        for intent in execute_intents:
            canonical = (intent.canonical_command or "").strip()
            if not canonical:
                return TaskPlanResult(error="Executable intent is missing canonical_command.")

            prepared_text = self._language_processor.process(canonical)
            segments = self._command_decomposer.decompose(prepared_text, known_commands)

            if len(segments) > 1 and intent.parameters:
                return TaskPlanResult(
                    error=(
                        "Parameterized intent cannot be safely decomposed into "
                        "multiple commands."
                    )
                )

            for segment in segments:
                if segment.lower() not in known:
                    return TaskPlanResult(
                        error=f"Unsupported command '{segment}' is not registered."
                    )

                if self._should_skip_open_chrome(
                    segment,
                    context=context,
                    has_browser_work=has_browser_work,
                ):
                    continue

                if segment.lower() == "open chrome" and intent.parameters:
                    return TaskPlanResult(
                        error="Command 'open chrome' does not accept parameters."
                    )

                step_parameters = self._parameters_for_segment(
                    segment,
                    intent.parameters,
                    single_segment=len(segments) == 1,
                )
                parameter_error = self._validate_step_parameters(segment, step_parameters)
                if parameter_error:
                    return TaskPlanResult(error=parameter_error)

                step_id = str(uuid.uuid4())
                depends_on = (previous_step_id,) if previous_step_id else ()
                steps.append(
                    TaskStep(
                        id=step_id,
                        kind="execute",
                        canonical_command=segment,
                        parameters=step_parameters,
                        referent=intent.referent,
                        depends_on=depends_on,
                        status="pending",
                        verification=_verification_for_command(segment),
                    )
                )
                previous_step_id = step_id

        if not steps:
            return TaskPlanResult(error="No executable task steps were planned.")

        task = Task(
            id=str(uuid.uuid4()),
            user_goal=user_goal,
            steps=tuple(steps),
            status="planned",
            current_step_index=0,
            created_from="intent_resolution",
        )
        return TaskPlanResult(task=task)

    @staticmethod
    def with_running(task: Task) -> Task:
        return replace(task, status="running")

    def _collect_segments(
        self,
        intents: list[ResolvedIntent],
        known_commands: list[str],
    ) -> list[str]:
        segments: list[str] = []
        for intent in intents:
            canonical = (intent.canonical_command or "").strip()
            if not canonical:
                continue
            prepared_text = self._language_processor.process(canonical)
            segments.extend(
                self._command_decomposer.decompose(prepared_text, known_commands)
            )
        return segments

    @staticmethod
    def _should_skip_open_chrome(
        segment: str,
        *,
        context: SessionContext,
        has_browser_work: bool,
    ) -> bool:
        if segment.lower() != "open chrome":
            return False
        browser = context.active_browser
        if not browser or not browser.verified:
            return False
        return has_browser_work

    @staticmethod
    def _parameters_for_segment(
        segment: str,
        intent_parameters: dict,
        *,
        single_segment: bool,
    ) -> dict:
        command = segment.strip().lower()
        if command == "open chrome":
            return {}
        if command in _PARAMETERIZED_COMMANDS:
            return dict(intent_parameters)
        if single_segment:
            return dict(intent_parameters)
        return {}

    @staticmethod
    def _validate_step_parameters(segment: str, parameters: dict) -> str | None:
        command = segment.strip().lower()
        if command == "open chrome" and parameters:
            return "Command 'open chrome' does not accept parameters."
        if command not in _PARAMETERIZED_COMMANDS:
            return None

        allowed_keys = _COMMAND_PARAMETER_KEYS[command]
        unexpected = set(parameters) - allowed_keys
        if unexpected:
            return (
                f"Command '{segment}' received unsupported parameters: "
                f"{sorted(unexpected)}."
            )
        return None


def _verification_for_command(command: str) -> VerificationSpec:
    normalized = command.strip().lower()
    if normalized == "open chrome":
        return VerificationSpec(kind="open_chrome")
    if normalized == "browser navigate":
        return VerificationSpec(kind="browser_navigate")
    if normalized == "browser search":
        return VerificationSpec(kind="browser_search")
    if normalized == "browser play result":
        return VerificationSpec(kind="browser_play_result")
    return VerificationSpec(kind="plugin_result")
