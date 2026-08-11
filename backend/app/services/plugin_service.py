"""Application service for the plugin registry API."""

from __future__ import annotations

from app.core.plugins.plugin_registry import PluginRegistry
from app.domain.schemas.plugin import PluginInfoResponse


class PluginService:
    """Translates plugin registry data into API responses."""

    def __init__(self, plugin_registry: PluginRegistry) -> None:
        self._plugin_registry = plugin_registry

    def list_plugins(self) -> list[PluginInfoResponse]:
        return [
            PluginInfoResponse(
                name=metadata.name,
                version=metadata.version,
                description=metadata.description,
                supported_commands=list(metadata.supported_commands),
            )
            for metadata in self._plugin_registry.list_installed()
        ]
