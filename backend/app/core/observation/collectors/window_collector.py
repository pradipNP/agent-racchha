"""Collect foreground and visible top-level window metadata."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from typing import Any

from app.core.computer_control.window_manager import WindowManager
from app.core.logger.logger import get_logger
from app.core.observation.constants import MAX_VISIBLE_WINDOWS
from app.core.observation.models import WindowInfo


class WindowCollector:
    """Best-effort window metadata collection using pywin32."""

    def __init__(self, *, window_manager: WindowManager | None = None) -> None:
        self._logger = get_logger(__name__)
        self._window_manager = window_manager or WindowManager()

    def collect(self) -> tuple[WindowInfo | None, tuple[WindowInfo, ...]]:
        if sys.platform != "win32":
            return None, ()

        try:
            import win32con
            import win32gui
            import win32process
        except ImportError:
            self._logger.debug("win32 modules unavailable for window collection.")
            return None, ()

        foreground_hwnd = win32gui.GetForegroundWindow()
        foreground = (
            self._build_window_info(
                foreground_hwnd,
                is_foreground=True,
                win32con=win32con,
                win32gui=win32gui,
                win32process=win32process,
            )
            if foreground_hwnd
            else None
        )

        windows: list[WindowInfo] = []

        def _callback(hwnd: int, _: object) -> bool:
            if len(windows) >= MAX_VISIBLE_WINDOWS:
                return False
            if not win32gui.IsWindowVisible(hwnd):
                return True
            title = win32gui.GetWindowText(hwnd)
            if not title.strip():
                return True
            info = self._build_window_info(
                hwnd,
                is_foreground=hwnd == foreground_hwnd,
                win32con=win32con,
                win32gui=win32gui,
                win32process=win32process,
            )
            if info is not None:
                windows.append(info)
            return True

        try:
            win32gui.EnumWindows(_callback, None)
        except Exception as exc:
            self._logger.debug("EnumWindows failed: %s", exc)

        return foreground, tuple(windows)

    def _build_window_info(
        self,
        hwnd: int,
        *,
        is_foreground: bool,
        win32con: Any,
        win32gui: Any,
        win32process: Any,
    ) -> WindowInfo | None:
        try:
            title = win32gui.GetWindowText(hwnd) or ""
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process_name = self._window_manager._process_image(pid) or None
            executable = self._executable_path(pid)
            window_state = self._window_state(hwnd, win32con=win32con, win32gui=win32gui)
            return WindowInfo(
                hwnd=hwnd,
                title=title,
                process_name=process_name,
                executable=executable,
                window_state=window_state,
                is_foreground=is_foreground,
            )
        except Exception as exc:
            self._logger.debug("Failed to collect window info for hwnd=%s: %s", hwnd, exc)
            return None

    @staticmethod
    def _window_state(hwnd: int, *, win32con: Any, win32gui: Any) -> str | None:
        try:
            placement = win32gui.GetWindowPlacement(hwnd)
            show_cmd = placement[1]
            if show_cmd == win32con.SW_SHOWMINIMIZED:
                return "minimized"
            if show_cmd == win32con.SW_SHOWMAXIMIZED:
                return "maximized"
            return "normal"
        except Exception:
            return None

    @staticmethod
    def _executable_path(pid: int) -> str | None:
        if sys.platform != "win32":
            return None
        try:
            import win32api
            import win32con

            access = win32con.PROCESS_QUERY_LIMITED_INFORMATION
            handle = win32api.OpenProcess(access, False, pid)
            if not handle:
                return None
            try:
                buffer_len = wintypes.DWORD(32768)
                buffer = ctypes.create_unicode_buffer(buffer_len.value)
                kernel32 = ctypes.windll.kernel32
                if not kernel32.QueryFullProcessImageNameW(
                    handle, 0, buffer, ctypes.byref(buffer_len)
                ):
                    return None
                return buffer.value or None
            finally:
                win32api.CloseHandle(handle)
        except Exception:
            return None
