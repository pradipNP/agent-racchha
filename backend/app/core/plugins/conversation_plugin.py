"""Handle conversational greetings and identity queries."""

from __future__ import annotations

from typing import Final

from app.core.command_engine.command import Command
from app.core.logger.logger import get_logger
from app.core.plugins.base_plugin import BasePlugin
from app.core.plugins.plugin_metadata import PluginMetadata
from app.core.plugins.plugin_result import PluginResult

_SUPPORTED_COMMANDS: Final[list[str]] = [
    "hello raksha",
    "hi raksha",
    "hey raksha",
    "good morning",
    "good afternoon",
    "good evening",
    "how are you",
    "who are you",
    "what is your name",
]

# Maps parsed (action, target) pairs to response messages.
_RESPONSES: Final[dict[tuple[str, str], str]] = {
    ("hello", "raksha"): "Hello! How can I help you today?",
    ("hi", "raksha"): "Hi! How can I help you today?",
    ("hey", "raksha"): "Hey! How can I help you today?",
    ("good", "morning"): "Good morning! I hope you have a wonderful day.",
    ("good", "afternoon"): "Good afternoon! How can I assist you?",
    ("good", "evening"): "Good evening! How can I assist you?",
    ("how", "are you"): "I'm doing well, thank you for asking!",
    ("who", "are you"): "I'm Racchha AI, your desktop operating assistant.",
    ("what", "is your name"): "My name is Racchha AI.",
}


class ConversationPlugin(BasePlugin):
    """Responds to conversational commands without external AI services."""

    def __init__(self) -> None:
        self._logger = get_logger(__name__)
        self._initialized = False

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="ConversationPlugin",
            version="1.0.0",
            description="Handles conversational greetings and identity queries",
            supported_commands=list(_SUPPORTED_COMMANDS),
        )

    def initialize(self) -> None:
        self._logger.info("ConversationPlugin initializing")
        self._initialized = True

    def execute(
        self,
        command: Command,
        *,
        parameters: dict | None = None,
    ) -> PluginResult:
        _ = parameters
        if not self._initialized:
            raise RuntimeError("ConversationPlugin must be initialized before execution.")

        response = _RESPONSES.get((command.action, command.target))

        if response is None:
            self._logger.warning(
                "ConversationPlugin received unsupported command: action=%s target=%s",
                command.action,
                command.target,
            )
            return PluginResult(
                status="error",
                message=f"ConversationPlugin does not handle '{command.raw}'.",
            )

        self._logger.info(
            "ConversationPlugin handled command: action=%s target=%s",
            command.action,
            command.target,
        )
        return PluginResult(status="success", message=response)

    def shutdown(self) -> None:
        self._logger.info("ConversationPlugin shutting down")
        self._initialized = False
