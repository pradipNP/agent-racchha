"""Remove conversational filler phrases from user input."""

from __future__ import annotations

import re
from typing import Final

# Longest phrases first to avoid partial replacements.
_POLITE_PHRASES: Final[tuple[str, ...]] = (
    "could you please",
    "can you please",
    "would you please",
    "will you please",
    "could you",
    "can you",
    "would you",
    "will you",
    "please",
    "kindly",
)


class PhraseFilter:
    """Strips polite or helper phrases that do not affect command intent."""

    def filter(self, text: str) -> str:
        filtered = text

        for phrase in _POLITE_PHRASES:
            filtered = re.sub(
                rf"\b{re.escape(phrase)}\b",
                " ",
                filtered,
                flags=re.IGNORECASE,
            )

        return re.sub(r"\s+", " ", filtered).strip()
