"""Application service bridging the API layer and command engine."""

from __future__ import annotations

from app.core.command_engine.command_engine import CommandEngine, CommandExecutionResult
from app.core.command_engine.decomposer import CommandDecomposer
from app.core.command_engine.parser import CommandParseError
from app.core.command_engine.registry import CommandNotSupportedError, CommandRegistry
from app.core.context.context_engine import ContextEngine
from app.core.intent.protocol import IntentResolver
from app.core.nlp.protocol import LanguageProcessor
from app.domain.schemas.command import CommandRequest, CommandResponse, CommandResultItem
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
    ) -> None:
        self._command_engine = command_engine
        self._language_processor = language_processor
        self._context_engine = context_engine
        self._command_registry = command_registry
        self._command_decomposer = command_decomposer
        self._intent_resolver = intent_resolver
        self._tts_service = tts_service

    def execute(self, request: CommandRequest) -> CommandResponse:
        context = self._context_engine.get_context()
        known_commands = self._command_registry.list_known_commands()
        resolved_intents = self._intent_resolver.resolve(
            request.command,
            context=context,
            available_commands=known_commands,
        )

        segments: list[str] = []
        for intent in resolved_intents:
            if intent.mode != "execute":
                continue

            resolved_command = intent.canonical_command
            prepared_text = self._language_processor.prepare_for_decomposition(
                resolved_command
            )
            segments.extend(
                self._command_decomposer.decompose(prepared_text, known_commands)
            )

        if not segments:
            raise CommandNotSupportedError(
                f"No executable command resolved from '{request.command}'."
            )

        if len(segments) == 1:
            return self._execute_single(request.command, segments[0])

        return self._execute_sequence(segments)

    def _execute_single(self, raw_command: str, segment: str) -> CommandResponse:
        normalized_command = self._language_processor.process(raw_command)

        _ = self._context_engine.get_context()
        result = self._command_engine.execute(normalized_command)
        response = self._to_response(result)

        if result.status == "success":
            self._update_context(normalized_command, result)
            self._tts_service.speak(result.message)

        return response

    def _execute_sequence(self, segments: list[str]) -> CommandResponse:
        _ = self._context_engine.get_context()
        results: list[CommandExecutionResult] = []

        for segment in segments:
            normalized_command = self._language_processor.process(segment)

            try:
                result = self._command_engine.execute(normalized_command)
            except (CommandParseError, CommandNotSupportedError) as exc:
                result = CommandExecutionResult(
                    plugin="None",
                    status="error",
                    message=str(exc),
                )
            else:
                if result.status == "success":
                    self._update_context(normalized_command, result)

            results.append(result)

        response = self._to_multi_response(segments, results)
        self._tts_service.speak_many(
            [result.message for result in results if result.status == "success"]
        )
        return response

    def _update_context(
        self, normalized_command: str, result: CommandExecutionResult
    ) -> None:
        self._context_engine.update(
            normalized_command=normalized_command,
            plugin_executed=result.plugin,
            application_referenced=self._extract_application(normalized_command),
        )

    @staticmethod
    def _extract_application(normalized_command: str) -> str:
        parts = normalized_command.split(maxsplit=1)
        return parts[1] if len(parts) == 2 else normalized_command

    @staticmethod
    def _to_response(result: CommandExecutionResult) -> CommandResponse:
        return CommandResponse(
            plugin=result.plugin,
            status=result.status,
            message=result.message,
        )

    @staticmethod
    def _to_multi_response(
        segments: list[str], results: list[CommandExecutionResult]
    ) -> CommandResponse:
        statuses = [result.status for result in results]
        if all(status == "success" for status in statuses):
            overall_status = "success"
        elif any(status == "success" for status in statuses):
            overall_status = "partial"
        else:
            overall_status = "error"

        combined_message = " ".join(result.message for result in results)
        result_items = [
            CommandResultItem(
                command=segment,
                plugin=result.plugin,
                status=result.status,
                message=result.message,
            )
            for segment, result in zip(segments, results, strict=True)
        ]

        return CommandResponse(
            plugin="Multiple",
            status=overall_status,
            message=combined_message,
            results=result_items,
        )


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
