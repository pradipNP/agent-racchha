"""Orchestrates command parsing, routing, and plugin execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.command_engine.command import Command
from app.core.command_engine.parser import CommandParser
from app.core.command_engine.registry import CommandRegistry
from app.core.events.event_bus import EventBus
from app.core.logger.logger import get_logger
from app.core.plugins.plugin_manager import PluginManager
from app.core.plugins.plugin_result import PluginResult


@dataclass(frozen=True, slots=True)
class CommandExecutionResult:
    """Final outcome produced by the command engine."""

    plugin: str
    status: str
    message: str
    verified: bool = True
    evidence: dict[str, Any] = field(default_factory=dict)


class CommandEngine:
    """Central coordinator: API → parse → resolve → execute."""

    COMMAND_RECEIVED = "command.received"
    COMMAND_EXECUTED = "command.executed"
    COMMAND_FAILED = "command.failed"

    def __init__(
        self,
        parser: CommandParser,
        registry: CommandRegistry,
        plugin_manager: PluginManager,
        event_bus: EventBus,
    ) -> None:
        self._parser = parser
        self._registry = registry
        self._plugin_manager = plugin_manager
        self._event_bus = event_bus
        self._logger = get_logger(__name__)

    def execute(
        self,
        raw_command: str,
        *,
        parameters: dict | None = None,
    ) -> CommandExecutionResult:
        self._logger.info("Executing command: %s", raw_command)

        try:
            command = self._parser.parse(raw_command)
            self._event_bus.publish(self.COMMAND_RECEIVED, command)

            plugin_name = self._registry.resolve(command)
            plugin_result = self._plugin_manager.execute(
                plugin_name,
                command,
                parameters=parameters,
            )

            result = self._to_execution_result(plugin_name, plugin_result)
            self._event_bus.publish(self.COMMAND_EXECUTED, result)
            return result

        except Exception as exc:
            self._event_bus.publish(self.COMMAND_FAILED, exc)
            raise

    @staticmethod
    def _to_execution_result(
        plugin_name: str, plugin_result: PluginResult
    ) -> CommandExecutionResult:
        return CommandExecutionResult(
            plugin=plugin_name,
            status=plugin_result.status,
            message=plugin_result.message,
            verified=plugin_result.verified,
            evidence=dict(plugin_result.evidence),
        )
