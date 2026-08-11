"""Domain model representing a parsed user command."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Command:
    """Immutable value object for a normalized command."""

    raw: str
    action: str
    target: str
