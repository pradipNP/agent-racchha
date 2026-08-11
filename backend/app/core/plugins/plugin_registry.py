"""Read-only catalog API for querying installed plugins."""

from __future__ import annotations

from app.core.plugins.plugin_manager import PluginManager
from app.core.plugins.plugin_metadata import PluginMetadata


class PluginRegistry:
    """
    Query surface for installed plugins.

    Separated from PluginManager so read operations stay independent of
    execution and lifecycle concerns (Interface Segregation).
    """

    def __init__(self, plugin_manager: PluginManager) -> None:
        self._plugin_manager = plugin_manager

    def list_installed(self) -> list[PluginMetadata]:
        """Return metadata for every registered plugin."""
        return self._plugin_manager.list_metadata()
