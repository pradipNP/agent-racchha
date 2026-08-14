"""Launch allowlisted Windows applications."""

from __future__ import annotations

import os
import subprocess
import sys

from app.core.computer_control.models import ActionResult
from app.core.computer_control.safety_policy import APPLICATION_LAUNCH_TARGETS


class ApplicationLauncher:
    """Launch applications using predefined safe targets only."""

    def launch(self, name: str) -> ActionResult:
        if sys.platform != "win32":
            return ActionResult(success=False, message="Application launch requires Windows.")

        key = name.strip().lower()
        targets = APPLICATION_LAUNCH_TARGETS.get(key)
        if not targets:
            return ActionResult(success=False, message=f"Application '{name}' is not allowlisted.")

        target = targets[0]
        try:
            if target.startswith("ms-"):
                os.startfile(target)  # noqa: S606
            else:
                subprocess.Popen(  # noqa: S603
                    [target],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except OSError as exc:
            return ActionResult(success=False, message=f"Failed to launch '{name}': {exc}")

        return ActionResult(
            success=True,
            message=f"Launched {name}.",
            evidence={"application": key, "target": target},
        )
