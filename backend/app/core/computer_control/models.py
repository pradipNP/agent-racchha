"""Typed computer action schema for goal execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal


class ActionType(StrEnum):
    LAUNCH_APPLICATION = "launch_application"
    FOCUS_WINDOW = "focus_window"
    MINIMIZE_WINDOW = "minimize_window"
    MAXIMIZE_WINDOW = "maximize_window"
    RESTORE_WINDOW = "restore_window"
    CLOSE_WINDOW = "close_window"
    PRESS_KEY = "press_key"
    HOTKEY = "hotkey"
    TYPE_TEXT = "type_text"
    CLICK_ELEMENT = "click_element"
    DOUBLE_CLICK_ELEMENT = "double_click_element"
    RIGHT_CLICK_ELEMENT = "right_click_element"
    SELECT_ELEMENT = "select_element"
    SCROLL = "scroll"
    NAVIGATE_PATH = "navigate_path"
    INSPECT_UI = "inspect_ui"
    WAIT = "wait"
    BROWSER_ACTION = "browser_action"


@dataclass(frozen=True, slots=True)
class UiSelector:
    """Semantic UI Automation selector — no coordinates."""

    name: str | None = None
    automation_id: str | None = None
    control_type: str | None = None
    class_name: str | None = None
    parent_name: str | None = None
    ancestor_name: str | None = None
    search_depth: int = 15
    must_be_enabled: bool = True
    must_be_visible: bool = True
    match_mode: Literal["exact", "contains", "regex"] = "contains"

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> UiSelector:
        if not isinstance(raw, dict):
            raise ValueError("UI selector must be an object.")
        depth = int(raw.get("search_depth", 15))
        match_mode = str(raw.get("match_mode", "contains")).strip().lower()
        if match_mode not in {"exact", "contains", "regex"}:
            raise ValueError(f"Unsupported selector match_mode: {match_mode}")
        ancestor = _optional_str(raw.get("ancestor_name")) or _optional_str(raw.get("parent_name"))
        return cls(
            name=_optional_str(raw.get("name")),
            automation_id=_optional_str(raw.get("automation_id")),
            control_type=_optional_str(raw.get("control_type")),
            class_name=_optional_str(raw.get("class_name")),
            parent_name=_optional_str(raw.get("parent_name")),
            ancestor_name=ancestor,
            search_depth=max(1, min(depth, 30)),
            must_be_enabled=bool(raw.get("must_be_enabled", True)),
            must_be_visible=bool(raw.get("must_be_visible", True)),
            match_mode=match_mode,  # type: ignore[arg-type]
        )


@dataclass(frozen=True, slots=True)
class ComputerAction:
    """One validated computer control step in a goal plan."""

    action: ActionType
    parameters: dict[str, Any] = field(default_factory=dict)
    expected: dict[str, Any] = field(default_factory=dict)
    description: str = ""

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ComputerAction:
        if not isinstance(raw, dict):
            raise ValueError("Computer action must be an object.")
        action_raw = raw.get("action")
        if not action_raw:
            raise ValueError("Computer action requires 'action'.")
        try:
            action = ActionType(str(action_raw).strip().lower())
        except ValueError as exc:
            raise ValueError(f"Unsupported action type: {action_raw}") from exc
        parameters = raw.get("parameters", {})
        expected = raw.get("expected", {})
        if not isinstance(parameters, dict):
            raise ValueError("Action parameters must be an object.")
        if not isinstance(expected, dict):
            raise ValueError("Action expected outcome must be an object.")
        description = str(raw.get("description", "")).strip()
        return cls(
            action=action,
            parameters=parameters,
            expected=expected,
            description=description,
        )


@dataclass(frozen=True, slots=True)
class ActionResult:
    """Outcome of executing one computer action."""

    success: bool
    message: str
    evidence: dict[str, Any] = field(default_factory=dict)


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
