"""Execution result returned by plugins."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class PluginResult:
    """Standardized result from plugin execution."""

    status: str
    message: str
    verified: bool = True
    evidence: dict[str, Any] = field(default_factory=dict)
