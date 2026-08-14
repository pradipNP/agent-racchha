"""Windows window management helpers."""

from __future__ import annotations

import subprocess
import sys
from typing import Any

from app.core.computer_control.models import ActionResult


class WindowManager:
    """Focus, minimize, maximize, and close top-level windows."""

    def focus(self, *, title_contains: str | None = None, process_name: str | None = None) -> ActionResult:
        window = self._find_window(title_contains=title_contains, process_name=process_name)
        if window is None:
            return ActionResult(success=False, message="Matching window was not found.")
        hwnd = window["hwnd"]
        try:
            import win32con
            import win32gui

            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
        except Exception as exc:
            return ActionResult(success=False, message=f"Failed to focus window: {exc}")
        return ActionResult(
            success=True,
            message="Window focused.",
            evidence={"hwnd": hwnd, "title": window.get("title")},
        )

    def minimize(self, *, title_contains: str | None = None, process_name: str | None = None) -> ActionResult:
        return self._window_command(
            title_contains=title_contains,
            process_name=process_name,
            command="minimize",
        )

    def maximize(self, *, title_contains: str | None = None, process_name: str | None = None) -> ActionResult:
        return self._window_command(
            title_contains=title_contains,
            process_name=process_name,
            command="maximize",
        )

    def restore(self, *, title_contains: str | None = None, process_name: str | None = None) -> ActionResult:
        return self._window_command(
            title_contains=title_contains,
            process_name=process_name,
            command="restore",
        )

    def close(self, *, title_contains: str | None = None, process_name: str | None = None) -> ActionResult:
        return self._window_command(
            title_contains=title_contains,
            process_name=process_name,
            command="close",
        )

    def foreground_info(self) -> dict[str, Any]:
        if sys.platform != "win32":
            return {}
        try:
            import win32gui
            import win32process

            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return {}
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            title = win32gui.GetWindowText(hwnd)
            return {"hwnd": hwnd, "pid": pid, "title": title}
        except Exception:
            return {}

    def _window_command(
        self,
        *,
        title_contains: str | None,
        process_name: str | None,
        command: str,
    ) -> ActionResult:
        window = self._find_window(title_contains=title_contains, process_name=process_name)
        if window is None:
            if command == "minimize" and not title_contains and not process_name:
                window = self._foreground_window()
            if window is None:
                return ActionResult(success=False, message="Matching window was not found.")
        hwnd = window["hwnd"]
        try:
            import win32con
            import win32gui

            if command == "minimize":
                win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            elif command == "maximize":
                win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
            elif command == "restore":
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            elif command == "close":
                win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
        except Exception as exc:
            return ActionResult(success=False, message=f"Failed to {command} window: {exc}")
        return ActionResult(
            success=True,
            message=f"Window {command}d.",
            evidence={"hwnd": hwnd, "title": window.get("title"), "command": command},
        )

    def _find_window(
        self,
        *,
        title_contains: str | None,
        process_name: str | None,
    ) -> dict[str, Any] | None:
        if sys.platform != "win32":
            return None
        try:
            import win32gui
            import win32process
        except ImportError:
            return None

        title_filter = (title_contains or "").lower()
        process_filter = (process_name or "").lower().removesuffix(".exe")
        matches: list[dict[str, Any]] = []

        def _callback(hwnd: int, _: object) -> bool:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            title = win32gui.GetWindowText(hwnd)
            if title_filter and title_filter not in title.lower():
                return True
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            image = self._process_image(pid)
            if process_filter and process_filter not in image.lower():
                return True
            matches.append({"hwnd": hwnd, "title": title, "pid": pid, "process": image})
            return True

        win32gui.EnumWindows(_callback, None)
        if not matches:
            return None
        return matches[0]

    def _foreground_window(self) -> dict[str, Any] | None:
        info = self.foreground_info()
        if not info:
            return None
        return info

    @staticmethod
    def _process_image(pid: int) -> str:
        completed = subprocess.run(
            [
                "tasklist",
                "/FI",
                f"PID eq {pid}",
                "/FO",
                "CSV",
                "/NH",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        line = completed.stdout.splitlines()[0] if completed.stdout.splitlines() else ""
        parts = [part.strip('"') for part in line.split('","')]
        if parts:
            return parts[0]
        return ""
