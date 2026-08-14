"""Abstract contract for all Racchha AI command plugins."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.core.command_engine.command import Command
from app.core.plugins.plugin_metadata import PluginMetadata
from app.core.plugins.plugin_result import PluginResult


class BasePlugin(ABC):
    """Plugin interface — extend this to add new command handlers."""

    @property
    @abstractmethod
    def metadata(self) -> PluginMetadata:
        """Public plugin descriptor used by the registry API."""

    @property
    def name(self) -> str:
        """Unique plugin identifier; derived from metadata for consistency."""
        return self.metadata.name

    def initialize(self) -> None:
        """Called once when the plugin is discovered and registered."""

    @abstractmethod
    def execute(
        self,
        command: Command,
        *,
        parameters: dict | None = None,
    ) -> PluginResult:
        """Handle a parsed command and return a standardized result."""

    def shutdown(self) -> None:
        """Called when the application shuts down."""
