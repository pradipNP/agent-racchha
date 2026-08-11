"""Execution result returned by plugins."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PluginResult:
    """Standardized result from plugin execution."""

    status: str
    message: str
