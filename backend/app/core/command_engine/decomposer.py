"""Split compound utterances into sequential known commands."""

from __future__ import annotations


class CommandDecomposer:
    """
    Decompose normalized text into registered commands using longest-match-first
    greedy segmentation against plugin metadata.
    """

    def decompose(self, normalized_text: str, known_commands: list[str]) -> list[str]:
        normalized = normalized_text.strip().lower()
        if not normalized:
            return []

        sorted_commands = sorted(set(known_commands), key=len, reverse=True)
        segments: list[str] = []
        pos = 0

        while pos < len(normalized):
            while pos < len(normalized) and normalized[pos].isspace():
                pos += 1
            if pos >= len(normalized):
                break

            matched = self._match_at(normalized, pos, sorted_commands)
            if matched is None:
                return [normalized]

            segments.append(matched)
            pos += len(matched)

        if len(segments) <= 1:
            return [normalized]

        return segments

    @staticmethod
    def _match_at(text: str, start: int, known_commands: list[str]) -> str | None:
        for command in known_commands:
            if not text.startswith(command, start):
                continue

            end = start + len(command)
            if end == len(text) or text[end].isspace():
                return command

        return None
