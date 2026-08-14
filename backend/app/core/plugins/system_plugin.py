"""Launch common Windows system applications via standard library calls."""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Final

from app.core.command_engine.command import Command
from app.core.logger.logger import get_logger
from app.core.plugins.base_plugin import BasePlugin
from app.core.plugins.plugin_metadata import PluginMetadata
from app.core.plugins.plugin_result import PluginResult

_SUPPORTED_COMMANDS: Final[list[str]] = [
    "open notepad",
    "open calculator",
    "open paint",
    "open explorer",
    "open settings",
    "open task manager",
]

# Maps command targets to launch strategies.
_EXECUTABLE_TARGETS: Final[dict[str, list[str]]] = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "paint": ["mspaint.exe"],
    "explorer": ["explorer.exe"],
    "task manager": ["taskmgr.exe"],
}

_SETTINGS_URI: Final[str] = "ms-settings:"


class SystemPlugin(BasePlugin):
    """Launches built-in Windows utilities in response to open commands."""

    def __init__(self) -> None:
        self._logger = get_logger(__name__)
        self._initialized = False

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="SystemPlugin",
            version="1.0.0",
            description="Handles Windows system application commands",
            supported_commands=list(_SUPPORTED_COMMANDS),
        )

    def initialize(self) -> None:
        self._logger.info("SystemPlugin initializing")
        self._initialized = True

    def execute(
        self,
        command: Command,
        *,
        parameters: dict | None = None,
    ) -> PluginResult:
        _ = parameters
        if not self._initialized:
            raise RuntimeError("SystemPlugin must be initialized before execution.")

        if command.action != "open":
            return PluginResult(
                status="error",
                message=f"Unsupported action '{command.action}' for SystemPlugin.",
            )

        if sys.platform != "win32":
            return PluginResult(
                status="error",
                message="SystemPlugin is only supported on Windows.",
            )

        try:
            self._open_target(command.target)
        except FileNotFoundError:
            self._logger.exception("Executable not found for target: %s", command.target)
            return PluginResult(
                status="error",
                message=f"Application for '{command.target}' was not found on this system.",
            )
        except OSError as exc:
            self._logger.exception("Failed to launch target: %s", command.target)
            return PluginResult(
                status="error",
                message=f"Failed to open '{command.target}': {exc}",
            )

        self._logger.info("Launched system application: %s", command.target)
        return PluginResult(
            status="success",
            message=f"Opened {command.target}",
        )

    def shutdown(self) -> None:
        self._logger.info("SystemPlugin shutting down")
        self._initialized = False

    def _open_target(self, target: str) -> None:
        normalized_target = target.strip().lower()

        if normalized_target == "settings":
            self._launch_uri(_SETTINGS_URI)
            return

        executable = _EXECUTABLE_TARGETS.get(normalized_target)
        if executable is None:
            raise OSError(f"Unsupported system target '{target}'.")

        self._launch_executable(executable)

    @staticmethod
    def _launch_executable(command: list[str]) -> None:
        """
        Start a Windows process without blocking the caller.

        Uses subprocess.Popen which wraps CreateProcess on Windows.
        """
        subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )

    @staticmethod
    def _launch_uri(uri: str) -> None:
        """
        Open a Windows URI scheme via the shell.

        Uses os.startfile which wraps ShellExecuteW on Windows.
        """
        os.startfile(uri)  # type: ignore[attr-defined]
