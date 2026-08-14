"""Keyboard input through allowlisted keys and hotkeys."""

from __future__ import annotations

import sys
import time

from app.core.computer_control.models import ActionResult
from app.core.computer_control.safety_policy import ALLOWED_HOTKEYS, ALLOWED_PRESS_KEYS


class InputController:
    """Send allowlisted keys, hotkeys, and text to the active window."""

    def press_key(self, key: str) -> ActionResult:
        normalized = key.strip().lower()
        if normalized not in ALLOWED_PRESS_KEYS:
            return ActionResult(success=False, message=f"Key '{key}' is not allowlisted.")
        try:
            auto = self._uia()
            auto.SendKeys(self._key_to_uia(normalized), waitTime=0.05)
        except Exception as exc:
            return ActionResult(success=False, message=f"Failed to press key: {exc}")
        return ActionResult(success=True, message=f"Pressed {normalized}.", evidence={"key": normalized})

    def hotkey(self, keys: list[str]) -> ActionResult:
        normalized = tuple(key.strip().lower() for key in keys if key.strip())
        if normalized not in ALLOWED_HOTKEYS:
            return ActionResult(success=False, message="Hotkey is not allowlisted.")
        try:
            auto = self._uia()
            auto.SendKeys(self._hotkey_to_uia(normalized), waitTime=0.05)
        except Exception as exc:
            return ActionResult(success=False, message=f"Failed to send hotkey: {exc}")
        return ActionResult(success=True, message="Hotkey sent.", evidence={"keys": list(normalized)})

    def type_text(self, text: str) -> ActionResult:
        try:
            auto = self._uia()
            auto.SendKeys(text, interval=0.02, waitTime=0.05)
        except Exception as exc:
            return ActionResult(success=False, message=f"Failed to type text: {exc}")
        return ActionResult(
            success=True,
            message="Text typed.",
            evidence={"text_length": len(text)},
        )

    @staticmethod
    def _uia():
        if sys.platform != "win32":
            raise RuntimeError("UIAutomation requires Windows.")
        import uiautomation as auto

        return auto

    @staticmethod
    def _key_to_uia(key: str) -> str:
        mapping = {
            "enter": "{Enter}",
            "return": "{Enter}",
            "escape": "{Esc}",
            "esc": "{Esc}",
            "tab": "{Tab}",
            "space": " ",
            "backspace": "{Backspace}",
            "delete": "{Delete}",
            "up": "{Up}",
            "down": "{Down}",
            "left": "{Left}",
            "right": "{Right}",
            "home": "{Home}",
            "end": "{End}",
            "pageup": "{PageUp}",
            "pagedown": "{PageDown}",
            "f5": "{F5}",
        }
        return mapping.get(key, key)

    @staticmethod
    def _hotkey_to_uia(keys: tuple[str, ...]) -> str:
        parts: list[str] = []
        for key in keys:
            if key == "ctrl":
                parts.append("{Ctrl}")
            elif key == "alt":
                parts.append("{Alt}")
            elif key == "shift":
                parts.append("{Shift}")
            elif key == "win":
                parts.append("{Win}")
            else:
                parts.append(key)
        if len(parts) == 2 and parts[0].startswith("{") and not parts[1].startswith("{"):
            return f"{parts[0]}({parts[1]})"
        return "".join(parts)
