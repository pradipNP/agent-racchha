"""Contracts for natural-language preprocessing implementations."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LanguageProcessor(Protocol):
    """
    Normalizes raw user text into a command string for the Command Engine.

    Future AI-based implementations can replace or wrap rule-based processors
    while preserving this interface.
    """

    def process(self, raw_text: str) -> str:
        """Convert natural language input into a normalized command string."""

    def prepare_for_decomposition(self, raw_text: str) -> str:
        """Normalize raw text before splitting compound utterances."""
