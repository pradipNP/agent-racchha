"""Map common application aliases to canonical command targets."""

from __future__ import annotations

import re
from typing import Final

# Longest aliases first so multi-word phrases match before single words.
_APPLICATION_ALIASES: Final[tuple[tuple[str, str], ...]] = (
    ("text editor", "notepad"),
    ("file manager", "explorer"),
    ("task manager", "task manager"),
    ("calculator app", "calculator"),
    ("paint app", "paint"),
    ("web browser", "chrome"),
    ("browser", "chrome"),
)


class AliasMapper:
    """Rewrites known application aliases in the command target segment."""

    _FILLER_WORDS: Final[frozenset[str]] = frozenset({"the", "a", "an"})

    def map(self, text: str) -> str:
        if not text:
            return text

        parts = text.split(maxsplit=1)
        if len(parts) == 1:
            return self._replace_aliases(parts[0])

        action, target = parts
        target = self._remove_filler_words(target)
        target = self._replace_aliases(target)
        return f"{action} {target}".strip()

    def _remove_filler_words(self, target: str) -> str:
        tokens = [token for token in target.split() if token not in self._FILLER_WORDS]
        return " ".join(tokens)

    def _replace_aliases(self, target: str) -> str:
        mapped = target

        for alias, canonical in _APPLICATION_ALIASES:
            mapped = re.sub(
                rf"\b{re.escape(alias)}\b",
                canonical,
                mapped,
                flags=re.IGNORECASE,
            )

        return re.sub(r"\s+", " ", mapped).strip()
