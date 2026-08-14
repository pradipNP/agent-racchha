"""Validate computer actions before execution."""

from __future__ import annotations

import re
from typing import Any

from app.core.computer_control.models import ActionType, ComputerAction, UiSelector
from app.core.computer_control.safety_policy import (
    ALLOWED_APPLICATIONS,
    ALLOWED_HOTKEYS,
    ALLOWED_PRESS_KEYS,
    FORBIDDEN_PARAMETER_KEYS,
    MAX_ACTIONS_PER_GOAL,
    MAX_TYPE_TEXT_LENGTH,
)

_DRIVE_PATTERN = re.compile(r"^[A-Za-z]:\\?$")


class ActionValidationError(ValueError):
    """Raised when a computer action fails safety or schema validation."""


def validate_goal_actions(actions: list[ComputerAction]) -> None:
    if not actions:
        raise ActionValidationError("Goal must include at least one action.")
    if len(actions) > MAX_ACTIONS_PER_GOAL:
        raise ActionValidationError(
            f"Goal exceeds maximum of {MAX_ACTIONS_PER_GOAL} actions."
        )
    for action in actions:
        validate_action(action)


def validate_action(action: ComputerAction) -> None:
    _reject_forbidden_keys(action.parameters)
    _reject_forbidden_keys(action.expected)

    handler = _VALIDATORS.get(action.action)
    if handler is None:
        raise ActionValidationError(f"Unsupported action type: {action.action}")
    handler(action.parameters)


def parse_goal_actions(raw_actions: list[Any]) -> list[ComputerAction]:
    if not isinstance(raw_actions, list) or not raw_actions:
        raise ActionValidationError("goal_actions must be a non-empty array.")
    actions = [ComputerAction.from_dict(item) for item in raw_actions]
    validate_goal_actions(actions)
    return actions


def _reject_forbidden_keys(payload: dict[str, Any]) -> None:
    for key in payload:
        if key.lower() in FORBIDDEN_PARAMETER_KEYS:
            raise ActionValidationError(f"Forbidden parameter key: {key}")


def _require_str(parameters: dict[str, Any], key: str) -> str:
    value = parameters.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ActionValidationError(f"Action parameter '{key}' must be a non-empty string.")
    return value.strip()


def _optional_selector(parameters: dict[str, Any]) -> UiSelector:
    selector = parameters.get("selector")
    if selector is None:
        raise ActionValidationError("Element actions require a 'selector' object.")
    if not isinstance(selector, dict):
        raise ActionValidationError("UI selector must be an object.")
    _reject_forbidden_keys(selector)
    try:
        parsed = UiSelector.from_dict(selector)
    except ValueError as exc:
        raise ActionValidationError(str(exc)) from exc
    if parsed.match_mode == "regex" and parsed.name:
        try:
            re.compile(parsed.name)
        except re.error as exc:
            raise ActionValidationError(f"Invalid regex selector: {exc}") from exc
    return parsed


def _validate_launch_application(parameters: dict[str, Any]) -> None:
    name = _require_str(parameters, "name").lower()
    if name not in ALLOWED_APPLICATIONS:
        raise ActionValidationError(f"Application '{name}' is not allowlisted.")


def _validate_focus_window(parameters: dict[str, Any]) -> None:
    if not any(parameters.get(key) for key in ("title_contains", "process_name", "name")):
        raise ActionValidationError(
            "focus_window requires title_contains, process_name, or name."
        )


def _validate_window_target(parameters: dict[str, Any]) -> None:
    if not any(parameters.get(key) for key in ("title_contains", "process_name", "target")):
        raise ActionValidationError(
            "Window action requires title_contains, process_name, or target."
        )


def _validate_press_key(parameters: dict[str, Any]) -> None:
    key = _require_str(parameters, "key").lower()
    if key not in ALLOWED_PRESS_KEYS:
        raise ActionValidationError(f"Key '{key}' is not allowlisted.")


def _validate_hotkey(parameters: dict[str, Any]) -> None:
    keys_raw = parameters.get("keys")
    if not isinstance(keys_raw, list) or not keys_raw:
        raise ActionValidationError("hotkey requires a non-empty 'keys' array.")
    normalized = tuple(str(key).strip().lower() for key in keys_raw if str(key).strip())
    if normalized not in ALLOWED_HOTKEYS:
        raise ActionValidationError(f"Hotkey {normalized} is not allowlisted.")


def _validate_type_text(parameters: dict[str, Any]) -> None:
    text = _require_str(parameters, "text")
    if len(text) > MAX_TYPE_TEXT_LENGTH:
        raise ActionValidationError("type_text exceeds maximum allowed length.")


def _validate_element_action(parameters: dict[str, Any]) -> None:
    selector = _optional_selector(parameters)
    if not any([selector.name, selector.automation_id, selector.control_type]):
        raise ActionValidationError("Element selector requires name, automation_id, or control_type.")


def _validate_scroll(parameters: dict[str, Any]) -> None:
    amount = parameters.get("amount", 1)
    if not isinstance(amount, int) or amount == 0:
        raise ActionValidationError("scroll amount must be a non-zero integer.")


def _validate_navigate_path(parameters: dict[str, Any]) -> None:
    path = parameters.get("path") or parameters.get("drive")
    if not isinstance(path, str) or not path.strip():
        raise ActionValidationError("navigate_path requires 'path' or 'drive'.")
    normalized = path.strip()
    if parameters.get("drive"):
        if not _DRIVE_PATTERN.match(normalized):
            raise ActionValidationError("Invalid drive letter format.")
        return
    if ".." in normalized or normalized.startswith("\\\\"):
        raise ActionValidationError("Unsafe path navigation is not allowed.")


def _validate_inspect_ui(parameters: dict[str, Any]) -> None:
    scope = parameters.get("scope", "foreground")
    if scope not in {"foreground", "desktop"}:
        raise ActionValidationError("inspect_ui scope must be foreground or desktop.")


def _validate_wait(parameters: dict[str, Any]) -> None:
    milliseconds = parameters.get("milliseconds", parameters.get("ms", 500))
    if not isinstance(milliseconds, int) or milliseconds < 0 or milliseconds > 30_000:
        raise ActionValidationError("wait milliseconds must be an integer from 0 to 30000.")


def _validate_browser_action(parameters: dict[str, Any]) -> None:
    command = _require_str(parameters, "browser_command").lower()
    allowed = {
        "open chrome",
        "browser navigate",
        "browser search",
        "browser play result",
    }
    if command not in allowed:
        raise ActionValidationError(f"browser_action command '{command}' is not supported.")


_VALIDATORS = {
    ActionType.LAUNCH_APPLICATION: _validate_launch_application,
    ActionType.FOCUS_WINDOW: _validate_focus_window,
    ActionType.MINIMIZE_WINDOW: _validate_window_target,
    ActionType.MAXIMIZE_WINDOW: _validate_window_target,
    ActionType.RESTORE_WINDOW: _validate_window_target,
    ActionType.CLOSE_WINDOW: _validate_window_target,
    ActionType.PRESS_KEY: _validate_press_key,
    ActionType.HOTKEY: _validate_hotkey,
    ActionType.TYPE_TEXT: _validate_type_text,
    ActionType.CLICK_ELEMENT: _validate_element_action,
    ActionType.DOUBLE_CLICK_ELEMENT: _validate_element_action,
    ActionType.RIGHT_CLICK_ELEMENT: _validate_element_action,
    ActionType.SELECT_ELEMENT: _validate_element_action,
    ActionType.SCROLL: _validate_scroll,
    ActionType.NAVIGATE_PATH: _validate_navigate_path,
    ActionType.INSPECT_UI: _validate_inspect_ui,
    ActionType.WAIT: _validate_wait,
    ActionType.BROWSER_ACTION: _validate_browser_action,
}
