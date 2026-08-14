"""Discover Google Chrome on Windows."""

from __future__ import annotations

import os
from pathlib import Path


def discover_chrome_executable() -> Path | None:
    """Return the first existing Chrome executable path on this machine."""
    candidates: list[Path] = []

    program_files = os.environ.get("ProgramFiles")
    program_files_x86 = os.environ.get("ProgramFiles(x86)")
    local_app_data = os.environ.get("LOCALAPPDATA")

    if program_files:
        candidates.append(Path(program_files) / "Google" / "Chrome" / "Application" / "chrome.exe")
    if program_files_x86:
        candidates.append(
            Path(program_files_x86) / "Google" / "Chrome" / "Application" / "chrome.exe"
        )
    if local_app_data:
        candidates.append(
            Path(local_app_data) / "Google" / "Chrome" / "Application" / "chrome.exe"
        )

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    return None
