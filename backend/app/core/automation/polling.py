"""Polling helpers with explicit conditions instead of fixed sleeps."""

from __future__ import annotations

import time
from collections.abc import Callable


def poll_until(
    condition: Callable[[], bool],
    *,
    timeout_seconds: float = 30.0,
    interval_seconds: float = 0.25,
) -> bool:
    """Return True when condition() becomes truthy before timeout."""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(interval_seconds)
    return False
