"""Tests for computer action validation."""

from __future__ import annotations

import pytest

from app.core.computer_control.action_validator import ActionValidationError, validate_action
from app.core.computer_control.models import ActionType, ComputerAction


def test_restore_window_requires_target() -> None:
    action = ComputerAction(action=ActionType.RESTORE_WINDOW, parameters={})
    with pytest.raises(ActionValidationError, match="Window action requires"):
        validate_action(action)


def test_right_click_element_requires_semantic_selector() -> None:
    action = ComputerAction(
        action=ActionType.RIGHT_CLICK_ELEMENT,
        parameters={"selector": {"name": "Save", "control_type": "Button"}},
    )
    validate_action(action)


def test_select_element_rejects_coordinates() -> None:
    action = ComputerAction(
        action=ActionType.SELECT_ELEMENT,
        parameters={"selector": {"name": "D:", "x": 10, "y": 20}},
    )
    with pytest.raises(ActionValidationError, match="Forbidden parameter"):
        validate_action(action)


def test_select_element_rejects_invalid_regex() -> None:
    action = ComputerAction(
        action=ActionType.SELECT_ELEMENT,
        parameters={"selector": {"name": "[", "match_mode": "regex"}},
    )
    with pytest.raises(ActionValidationError, match="Invalid regex"):
        validate_action(action)


def test_click_element_accepts_extended_selector_fields() -> None:
    action = ComputerAction(
        action=ActionType.CLICK_ELEMENT,
        parameters={
            "selector": {
                "name": "Save",
                "control_type": "Button",
                "match_mode": "exact",
                "ancestor_name": "Toolbar",
                "must_be_enabled": True,
                "must_be_visible": True,
            }
        },
    )
    validate_action(action)
