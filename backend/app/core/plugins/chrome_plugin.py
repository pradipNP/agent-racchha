"""Chrome command plugin — stub only, does not launch the browser."""

from __future__ import annotations

from app.core.command_engine.command import Command
from app.core.logger.logger import get_logger
from app.core.plugins.base_plugin import BasePlugin
from app.core.plugins.plugin_metadata import PluginMetadata
from app.core.plugins.plugin_result import PluginResult


class ChromePlugin(BasePlugin):
    """Handles 'open chrome' commands without performing OS automation."""

    def __init__(self) -> None:
        self._logger = get_logger(__name__)
        self._initialized = False

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="ChromePlugin",
            version="1.0.0",
            description="Handles Chrome-related commands",
            supported_commands=["open chrome"],
        )

    def initialize(self) -> None:
        self._logger.info("ChromePlugin initializing")
        self._initialized = True

    def execute(self, command: Command) -> PluginResult:
        if not self._initialized:
            raise RuntimeError("ChromePlugin must be initialized before execution.")

        self._logger.info(
            "ChromePlugin received command: action=%s target=%s (stub — not launching)",
            command.action,
            command.target,
        )

        return PluginResult(status="success", message="Command executed")

    def shutdown(self) -> None:
        self._logger.info("ChromePlugin shutting down")
        self._initialized = False
