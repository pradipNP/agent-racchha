"""Parse raw command strings into structured Command objects."""

from __future__ import annotations

from app.core.command_engine.command import Command
from app.core.logger.logger import get_logger


class CommandParseError(ValueError):
    """Raised when a command string cannot be parsed."""


class CommandParser:
    """Converts plain-text commands into structured Command instances."""

    def __init__(self) -> None:
        self._logger = get_logger(__name__)

    def parse(self, raw_command: str) -> Command:
        normalized = raw_command.strip().lower()

        if not normalized:
            raise CommandParseError("Command cannot be empty.")

        parts = normalized.split(maxsplit=1)

        if len(parts) != 2:
            raise CommandParseError(
                "Command must contain an action and a target (e.g. 'open chrome')."
            )

        action, target = parts
        command = Command(raw=raw_command.strip(), action=action, target=target)

        self._logger.info("Parsed command: action=%s target=%s", action, target)
        return command
