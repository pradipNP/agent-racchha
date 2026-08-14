"""Filesystem navigation through File Explorer."""

from __future__ import annotations

import subprocess
import sys
from pathlib import PureWindowsPath

from app.core.computer_control.models import ActionResult


class FilesystemController:
    """Navigate Explorer to drives and folders using safe shell paths."""

    def navigate_path(self, *, path: str | None = None, drive: str | None = None) -> ActionResult:
        if sys.platform != "win32":
            return ActionResult(success=False, message="Filesystem navigation requires Windows.")

        target = self._normalize_target(path=path, drive=drive)
        if target is None:
            return ActionResult(success=False, message="Invalid navigation target.")

        try:
            subprocess.Popen(  # noqa: S603
                ["explorer.exe", target],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            return ActionResult(success=False, message=f"Failed to open path: {exc}")

        return ActionResult(
            success=True,
            message=f"Opened {target}.",
            evidence={"path": target},
        )

    @staticmethod
    def _normalize_target(*, path: str | None, drive: str | None) -> str | None:
        if drive:
            letter = drive.strip().upper().replace("\\", "").replace(":", "")
            if len(letter) != 1 or not letter.isalpha():
                return None
            return f"{letter}:\\"

        if not path:
            return None

        raw = path.strip()
        if raw.upper().endswith(":\\") or raw.upper().endswith(":"):
            letter = raw[0]
            if letter.isalpha():
                return f"{letter.upper()}:\\"

        normalized = str(PureWindowsPath(raw))
        if ".." in normalized or normalized.startswith("\\\\"):
            return None
        return normalized
