"""Application service bridging the API layer and command engine."""

from __future__ import annotations

from app.core.command_engine.command_engine import CommandEngine
from app.core.command_engine.decomposer import CommandDecomposer
from app.core.command_engine.parser import CommandParseError
from app.core.command_engine.registry import CommandNotSupportedError, CommandRegistry
from app.core.context.context_engine import ContextEngine
from app.core.intent.models import ResolvedIntent
from app.core.intent.protocol import IntentResolver
from app.core.nlp.protocol import LanguageProcessor
from app.core.task.executor import TaskExecutor
from app.core.task.models import TASK_FAILURE_SPEECH
from app.core.task.planner import TaskPlanner
from app.domain.schemas.command import CommandRequest, CommandResponse, CommandResultItem
from app.core.goal.goal_executor import GoalExecutor
from app.core.goal.goal_planner import GoalPlanner
from app.services.tts_service import TTSService


class CommandService:
    """Translates API requests into command engine invocations."""

    def __init__(
        self,
        command_engine: CommandEngine,
        language_processor: LanguageProcessor,
        context_engine: ContextEngine,
        command_registry: CommandRegistry,
        command_decomposer: CommandDecomposer,
        intent_resolver: IntentResolver,
        tts_service: TTSService,
        task_planner: TaskPlanner,
        task_executor: TaskExecutor,
        goal_planner: GoalPlanner | None = None,
        goal_executor: GoalExecutor | None = None,
    ) -> None:
        self._command_engine = command_engine
        self._language_processor = language_processor
        self._context_engine = context_engine
        self._command_registry = command_registry
        self._command_decomposer = command_decomposer
        self._intent_resolver = intent_resolver
        self._tts_service = tts_service
        self._task_planner = task_planner
        self._task_executor = task_executor
        self._goal_planner = goal_planner or GoalPlanner()
        self._goal_executor = goal_executor or GoalExecutor()

    def execute(self, request: CommandRequest) -> CommandResponse:
        user_utterance = request.command
        context = self._context_engine.get_context()
        known_commands = self._command_registry.list_known_commands()
        resolved_intents = self._intent_resolver.resolve(
            user_utterance,
            context=context,
            available_commands=known_commands,
        )

        execute_intents = [intent for intent in resolved_intents if intent.mode == "execute"]
        if execute_intents:
            return self._execute_task(user_utterance, execute_intents, known_commands)

        goal_intents = [intent for intent in resolved_intents if intent.mode == "goal"]
        if goal_intents:
            return self._execute_goal(user_utterance, goal_intents)

        if not resolved_intents:
            raise CommandNotSupportedError(
                f"No executable command resolved from '{user_utterance}'."
            )

        return self._respond_from_intent(user_utterance, resolved_intents[0])

    def _execute_task(
        self,
        user_utterance: str,
        execute_intents: list[ResolvedIntent],
        known_commands: list[str],
    ) -> CommandResponse:
        context = self._context_engine.get_context()
        plan_result = self._task_planner.plan(
            user_utterance,
            execute_intents,
            context=context,
            known_commands=known_commands,
        )

        if plan_result.error or plan_result.task is None:
            error_message = plan_result.error or "Task planning failed."
            if "not registered" in error_message.lower():
                raise CommandNotSupportedError(error_message)
            return self._fail_task(user_utterance, execute_intents[-1], error_message)

        running_task = TaskPlanner.with_running(plan_result.task)
        self._context_engine.set_active_task(running_task)

        execution_result = self._task_executor.execute(running_task)
        self._context_engine.set_active_task(execution_result.task)

        self._tts_service.speak(execution_result.spoken_message)

        last_successful_step = next(
            (
                step
                for step in reversed(execution_result.task.steps)
                if step.status == "succeeded"
            ),
            None,
        )
        normalized_command = last_successful_step.normalized_command if last_successful_step else None
        plugin_executed = last_successful_step.plugin if last_successful_step else None

        self._record_interaction(
            user_utterance,
            execute_intents[-1],
            execution_result.spoken_message,
            normalized_command=normalized_command,
            plugin_executed=plugin_executed,
        )

        if len(execution_result.task.steps) == 1:
            return CommandResponse(
                plugin=execution_result.plugin,
                status=execution_result.status,
                message=execution_result.api_message,
            )

        result_items = [
            CommandResultItem(
                command=step.canonical_command,
                plugin=step.plugin or "None",
                status="success" if step.status == "succeeded" else "error",
                message=step.message or "",
            )
            for step in execution_result.task.steps
        ]
        return CommandResponse(
            plugin=execution_result.plugin,
            status=execution_result.status,
            message=execution_result.api_message,
            results=result_items,
        )

    def _execute_goal(
        self,
        user_utterance: str,
        goal_intents: list[ResolvedIntent],
    ) -> CommandResponse:
        context = self._context_engine.get_context()
        plan_result = self._goal_planner.plan(
            user_utterance,
            goal_intents,
            context=context,
        )
        if plan_result.error or plan_result.plan is None:
            error_message = plan_result.error or "Goal planning failed."
            return self._fail_goal(user_utterance, goal_intents[-1], error_message)

        plan = plan_result.plan
        self._context_engine.set_active_goal(
            active_goal=plan.user_goal,
            goal_status="running",
            completed_steps=0,
            total_steps=len(plan.actions),
        )

        response_message = (goal_intents[-1].response_message or "").strip() or None
        execution_result = self._goal_executor.execute(
            plan,
            response_message=response_message,
            context_engine=self._context_engine,
        )
        self._tts_service.speak(execution_result.spoken_message)

        if execution_result.success:
            self._context_engine.clear_active_goal()
        elif not execution_result.steps:
            self._context_engine.set_active_goal(
                active_goal=plan.user_goal,
                goal_status="failed",
                completed_steps=0,
                total_steps=len(plan.actions),
            )

        self._record_interaction(
            user_utterance,
            goal_intents[-1],
            execution_result.spoken_message,
            normalized_command=plan.user_goal,
            plugin_executed=execution_result.plugin,
        )

        result_items = [
            CommandResultItem(
                command=step.action,
                plugin=execution_result.plugin,
                status="success" if step.verified else "error",
                message=step.message,
            )
            for step in execution_result.steps
        ]
        return CommandResponse(
            plugin=execution_result.plugin,
            status=execution_result.status,
            message=execution_result.api_message,
            results=result_items if result_items else None,
        )

    def _fail_goal(
        self,
        user_utterance: str,
        intent: ResolvedIntent,
        error_message: str,
    ) -> CommandResponse:
        self._tts_service.speak(TASK_FAILURE_SPEECH)
        self._record_interaction(
            user_utterance,
            intent,
            TASK_FAILURE_SPEECH,
        )
        return CommandResponse(
            plugin="GoalExecutor",
            status="error",
            message=error_message,
        )

    def _fail_task(
        self,
        user_utterance: str,
        intent: ResolvedIntent,
        error_message: str,
    ) -> CommandResponse:
        self._tts_service.speak(TASK_FAILURE_SPEECH)
        self._record_interaction(
            user_utterance,
            intent,
            TASK_FAILURE_SPEECH,
        )
        return CommandResponse(
            plugin="Task",
            status="error",
            message=error_message,
        )

    def _respond_from_intent(
        self, user_utterance: str, intent: ResolvedIntent
    ) -> CommandResponse:
        if intent.mode == "conversation":
            message = (intent.response_message or "").strip()
            plugin = "ConversationPlugin"
        elif intent.mode == "clarify":
            message = (intent.clarification_message or "").strip()
            plugin = "Clarification"
        elif intent.mode == "unsupported":
            message = (
                (intent.response_message or intent.clarification_message or "").strip()
                or "Sorry, that capability is not supported yet."
            )
            plugin = "Unsupported"
        else:
            raise CommandNotSupportedError(
                f"No executable command resolved from intent mode '{intent.mode}'."
            )

        if not message:
            raise CommandNotSupportedError(
                "Intent response did not include a message to return."
            )

        self._record_interaction(user_utterance, intent, message)
        self._tts_service.speak(message)
        return CommandResponse(plugin=plugin, status="success", message=message)

    def _record_interaction(
        self,
        user_utterance: str,
        intent: ResolvedIntent,
        assistant_message: str,
        *,
        normalized_command: str | None = None,
        plugin_executed: str | None = None,
    ) -> None:
        application_referenced = (
            self._extract_application(normalized_command)
            if normalized_command
            else None
        )
        canonical_command = (intent.canonical_command or "").strip() or normalized_command
        self._context_engine.record_interaction(
            user_message=user_utterance,
            assistant_message=assistant_message,
            mode=intent.mode,
            canonical_command=canonical_command,
            referent=intent.referent,
            normalized_command=normalized_command,
            plugin_executed=plugin_executed,
            application_referenced=application_referenced,
        )

    @staticmethod
    def _extract_application(normalized_command: str) -> str:
        parts = normalized_command.split(maxsplit=1)
        return parts[1] if len(parts) == 2 else normalized_command


class CommandServiceError(Exception):
    """Base exception for command service failures."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def map_command_error(exc: Exception) -> CommandServiceError:
    if isinstance(exc, CommandParseError):
        return CommandServiceError(str(exc), status_code=400)
    if isinstance(exc, CommandNotSupportedError):
        return CommandServiceError(str(exc), status_code=404)
    raise exc
