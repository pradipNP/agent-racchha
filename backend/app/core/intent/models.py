"""Structured intent models for the command resolution pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

IntentMode = Literal["execute", "clarify", "conversation", "unsupported"]


@dataclass(frozen=True, slots=True)
class ResolvedIntent:
    """A resolved user intent ready for the existing command pipeline."""

    canonical_command: str
    confidence: float = 1.0
    parameters: dict[str, Any] = field(default_factory=dict)
    referent: str | None = None
    mode: IntentMode = "execute"
    clarification_message: str | None = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")
