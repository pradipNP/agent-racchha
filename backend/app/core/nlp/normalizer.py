"""Text normalization utilities for the NLP layer."""

from __future__ import annotations

import re


class TextNormalizer:
    """Applies lowercase conversion, punctuation removal, and whitespace cleanup."""

    _PUNCTUATION_PATTERN = re.compile(r"[^\w\s]")

    def normalize(self, text: str) -> str:
        lowered = text.lower()
        without_punctuation = self._PUNCTUATION_PATTERN.sub(" ", lowered)
        return re.sub(r"\s+", " ", without_punctuation).strip()
