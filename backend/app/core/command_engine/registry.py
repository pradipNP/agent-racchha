"""Map parsed commands to plugin identifiers."""

from __future__ import annotations

from app.core.command_engine.command import Command
from app.core.logger.logger import get_logger


class CommandNotSupportedError(ValueError):
    """Raised when no plugin is registered for a command."""


class CommandRegistry:
    """Resolves commands to plugin names using explicit routing rules."""

    def __init__(self) -> None:
        self._routes: dict[tuple[str, str], str] = {}
        self._logger = get_logger(__name__)

    def resolve(self, command: Command) -> str:
        plugin_name = self._routes.get((command.action, command.target))

        if plugin_name is None:
            self._logger.warning(
                "No plugin registered for action=%s target=%s",
                command.action,
                command.target,
            )
            raise CommandNotSupportedError(
                f"No plugin registered for command '{command.raw}'."
            )

        self._logger.info(
            "Resolved command '%s' to plugin '%s'", command.raw, plugin_name
        )
        return plugin_name

    def register(self, action: str, target: str, plugin_name: str) -> None:
        """Register a command route without modifying existing plugins."""
        self._routes[(action.lower(), target.lower())] = plugin_name

    def list_known_commands(self) -> list[str]:
        """Return registered command strings derived from plugin metadata."""
        return [f"{action} {target}" for action, target in self._routes.keys()]

    def register_from_supported_commands(
        self, plugin_name: str, supported_commands: list[str]
    ) -> None:
        """Build routes from a plugin's declared supported_commands metadata."""
        for raw_command in supported_commands:
            parts = raw_command.strip().lower().split(maxsplit=1)

            if len(parts) != 2:
                self._logger.warning(
                    "Skipping invalid supported command '%s' for plugin '%s'",
                    raw_command,
                    plugin_name,
                )
                continue

            action, target = parts
            self.register(action, target, plugin_name)
