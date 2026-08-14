"""Safety limits for read-only desktop observation."""

from __future__ import annotations

from typing import Final

MAX_UIA_DEPTH: Final[int] = 8
MAX_UIA_NODES: Final[int] = 150
MAX_SUMMARY_CHARS: Final[int] = 4000
DEFAULT_OBSERVATION_TIMEOUT_SECONDS: Final[float] = 5.0
MAX_VISIBLE_WINDOWS: Final[int] = 20
