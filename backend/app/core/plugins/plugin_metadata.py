"""Immutable metadata describing an installed plugin."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PluginMetadata:
    """Public descriptor exposed by the plugin registry API."""

    name: str
    version: str
    description: str
    supported_commands: list[str]
