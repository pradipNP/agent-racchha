"""Normalize command verbs to the canonical action expected by the engine."""

from __future__ import annotations

import re
from typing import Final

_CANONICAL_VERB: Final[str] = "open"

_VERB_SYNONYMS: Final[frozenset[str]] = frozenset(
    {"launch", "start", "run", "execute", "open"}
)


class VerbNormalizer:
    """Maps synonyms such as 'launch' and 'start' to the canonical verb 'open'."""

    def normalize(self, text: str) -> str:
        if not text:
            return text

        tokens = text.split()
        if not tokens:
            return text

        if tokens[0] in _VERB_SYNONYMS:
            tokens[0] = _CANONICAL_VERB

        normalized = " ".join(tokens)
        return re.sub(r"\s+", " ", normalized).strip()
