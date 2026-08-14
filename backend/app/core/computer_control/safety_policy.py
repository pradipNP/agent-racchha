"""Safety limits and allowlists for computer control actions."""

from __future__ import annotations

from typing import Final

MAX_ACTIONS_PER_GOAL: Final[int] = 20
MAX_REPLAN_ATTEMPTS: Final[int] = 2
MAX_ACTIONS_PER_REPLAN: Final[int] = 5
DEFAULT_ACTION_TIMEOUT_SECONDS: Final[float] = 30.0
DEFAULT_GOAL_TIMEOUT_SECONDS: Final[float] = 180.0
DEFAULT_REPLAN_TIMEOUT_SECONDS: Final[float] = 15.0
DEFAULT_UIA_ELEMENT_WAIT_SECONDS: Final[float] = 5.0
DEFAULT_UIA_ELEMENT_POLL_INTERVAL_SECONDS: Final[float] = 0.25
MAX_TYPE_TEXT_LENGTH: Final[int] = 2000

ALLOWED_APPLICATIONS: Final[frozenset[str]] = frozenset(
    {
        "notepad",
        "calculator",
        "calc",
        "paint",
        "explorer",
        "file manager",
        "file explorer",
        "chrome",
        "settings",
        "task manager",
    }
)

APPLICATION_LAUNCH_TARGETS: Final[dict[str, list[str]]] = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "paint": ["mspaint.exe"],
    "explorer": ["explorer.exe"],
    "file manager": ["explorer.exe"],
    "file explorer": ["explorer.exe"],
    "task manager": ["taskmgr.exe"],
    "settings": ["ms-settings:"],
}

ALLOWED_PRESS_KEYS: Final[frozenset[str]] = frozenset(
    {
        "enter",
        "return",
        "escape",
        "esc",
        "tab",
        "space",
        "backspace",
        "delete",
        "up",
        "down",
        "left",
        "right",
        "home",
        "end",
        "pageup",
        "pagedown",
        "f5",
    }
)

ALLOWED_HOTKEYS: Final[frozenset[tuple[str, ...]]] = frozenset(
    {
        ("ctrl", "c"),
        ("ctrl", "v"),
        ("ctrl", "a"),
        ("ctrl", "s"),
        ("alt", "tab"),
        ("alt", "f4"),
        ("win", "e"),
        ("win", "d"),
    }
)

FORBIDDEN_PARAMETER_KEYS: Final[frozenset[str]] = frozenset(
    {
        "shell",
        "command",
        "cmd",
        "powershell",
        "script",
        "python",
        "executable_path",
        "exe_path",
        "code",
        "delete",
        "format",
        "x",
        "y",
        "coordinate",
        "coordinates",
    }
)
