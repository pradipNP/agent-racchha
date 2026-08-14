"""Discover, lifecycle-manage, and dispatch commands to plugins."""

from __future__ import annotations

from app.core.command_engine.command import Command
from app.core.logger.logger import get_logger
from app.core.plugins.base_plugin import BasePlugin
from app.core.plugins.plugin_discovery import discover_plugins
from app.core.plugins.plugin_metadata import PluginMetadata
from app.core.plugins.plugin_result import PluginResult


class PluginNotFoundError(ValueError):
    """Raised when a resolved plugin name has no registered implementation."""


class PluginManager:
    """Registry and dispatcher for command plugins."""

    def __init__(self, auto_discover: bool = True) -> None:
        self._plugins: dict[str, BasePlugin] = {}
        self._logger = get_logger(__name__)

        if auto_discover:
            for plugin in discover_plugins():
                self.register(plugin)

    def register(self, plugin: BasePlugin) -> None:
        if plugin.name in self._plugins:
            raise ValueError(f"Plugin '{plugin.name}' is already registered.")

        plugin.initialize()
        self._plugins[plugin.name] = plugin
        self._logger.info("Registered plugin: %s v%s", plugin.name, plugin.metadata.version)

    def get(self, plugin_name: str) -> BasePlugin:
        plugin = self._plugins.get(plugin_name)

        if plugin is None:
            raise PluginNotFoundError(f"Plugin '{plugin_name}' is not registered.")

        return plugin

    def execute(
        self,
        plugin_name: str,
        command: Command,
        *,
        parameters: dict | None = None,
    ) -> PluginResult:
        plugin = self.get(plugin_name)
        self._logger.info("Dispatching command to plugin: %s", plugin_name)
        return plugin.execute(command, parameters=parameters)

    def list_metadata(self) -> list[PluginMetadata]:
        return [plugin.metadata for plugin in self._plugins.values()]

    def shutdown_all(self) -> None:
        self._logger.info("Shutting down %d plugin(s)", len(self._plugins))

        for plugin in self._plugins.values():
            plugin.shutdown()
