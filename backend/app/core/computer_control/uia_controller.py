"""UI Automation element interaction."""

from __future__ import annotations

import sys
import time
from typing import Any

from dataclasses import asdict

from app.core.computer_control.models import ActionResult, UiSelector
from app.core.computer_control.safety_policy import (
    DEFAULT_UIA_ELEMENT_POLL_INTERVAL_SECONDS,
    DEFAULT_UIA_ELEMENT_WAIT_SECONDS,
)


class UiaController:
    """Find and interact with UI elements via semantic selectors."""

    def click_element(
        self,
        selector: UiSelector,
        *,
        wait_seconds: float | None = None,
    ) -> ActionResult:
        return self._element_action(selector, action="click", wait_seconds=wait_seconds)

    def double_click_element(
        self,
        selector: UiSelector,
        *,
        wait_seconds: float | None = None,
    ) -> ActionResult:
        return self._element_action(selector, action="double_click", wait_seconds=wait_seconds)

    def right_click_element(
        self,
        selector: UiSelector,
        *,
        wait_seconds: float | None = None,
    ) -> ActionResult:
        return self._element_action(selector, action="right_click", wait_seconds=wait_seconds)

    def select_element(
        self,
        selector: UiSelector,
        *,
        wait_seconds: float | None = None,
    ) -> ActionResult:
        return self._element_action(selector, action="select", wait_seconds=wait_seconds)

    def scroll(self, amount: int, selector: UiSelector | None = None) -> ActionResult:
        try:
            element = (
                self.wait_for_element(selector)
                if selector
                else self._foreground_control()
            )
            if element is None:
                return ActionResult(success=False, message="Scroll target was not found.")
            if amount > 0:
                element.WheelUp(abs(amount))
            else:
                element.WheelDown(abs(amount))
        except Exception as exc:
            return ActionResult(success=False, message=f"Scroll failed: {exc}")
        return ActionResult(success=True, message="Scrolled.", evidence={"amount": amount})

    def inspect(self, scope: str = "foreground") -> dict[str, Any]:
        try:
            if scope == "desktop":
                root = self._uia().GetRootControl()
            else:
                root = self._foreground_control()
            if root is None:
                return {}
            metadata = self.read_element_metadata(root)
            if metadata is None:
                return {}
            return {"scope": scope, **metadata}
        except Exception:
            return {}

    def get_foreground_control(self):
        """Return the UIA control for the foreground window (read-only)."""
        return self._foreground_control()

    def wait_for_element(
        self,
        selector: UiSelector,
        *,
        wait_seconds: float | None = None,
    ):
        timeout = self._bounded_wait_seconds(wait_seconds)
        deadline = time.monotonic() + timeout
        last_error: str | None = None

        while time.monotonic() < deadline:
            element = self._find_element(selector)
            if element is not None and self._live_element_usable(element, selector):
                return element
            if element is not None:
                last_error = "Element was found but is not enabled/visible."
            else:
                last_error = "Element was not found."
            time.sleep(DEFAULT_UIA_ELEMENT_POLL_INTERVAL_SECONDS)
        return None

    def element_is_enabled(self, control: Any) -> bool:
        try:
            return bool(getattr(control, "IsEnabled", True))
        except Exception:
            return False

    def element_is_visible(self, control: Any) -> bool:
        try:
            return bool(getattr(control, "IsOffscreen", False) is False)
        except Exception:
            return False

    @staticmethod
    def read_element_metadata(control: Any) -> dict[str, Any] | None:
        """Extract read-only metadata from one UIA control."""
        try:
            bounding = getattr(control, "BoundingRectangle", None)
            rect = None
            if bounding is not None:
                rect = {
                    "left": int(getattr(bounding, "left", 0)),
                    "top": int(getattr(bounding, "top", 0)),
                    "right": int(getattr(bounding, "right", 0)),
                    "bottom": int(getattr(bounding, "bottom", 0)),
                }
            return {
                "name": str(getattr(control, "Name", "") or ""),
                "control_type": str(getattr(control, "ControlTypeName", "") or ""),
                "automation_id": str(getattr(control, "AutomationId", "") or ""),
                "class_name": str(getattr(control, "ClassName", "") or ""),
                "enabled": bool(getattr(control, "IsEnabled", True)),
                "visible": bool(getattr(control, "IsOffscreen", False) is False),
                "bounding_rect": rect,
            }
        except Exception:
            return None

    def _element_action(
        self,
        selector: UiSelector,
        *,
        action: str,
        wait_seconds: float | None = None,
    ) -> ActionResult:
        try:
            element = self.wait_for_element(selector, wait_seconds=wait_seconds)
            if element is None:
                return ActionResult(
                    success=False,
                    message=f"UI element was not found for {action}.",
                    evidence={"selector": asdict(selector), "action": action},
                )
            if action == "click":
                element.Click()
            elif action == "double_click":
                element.DoubleClick()
            elif action == "right_click":
                element.RightClick()
            elif action == "select":
                if hasattr(element, "Select"):
                    element.Select()
                else:
                    element.Click()
            else:
                return ActionResult(success=False, message=f"Unsupported element action: {action}")
        except Exception as exc:
            return ActionResult(
                success=False,
                message=f"Element {action} failed: {exc}",
                evidence={"selector": asdict(selector), "action": action},
            )
        metadata = self.read_element_metadata(element) or {}
        return ActionResult(
            success=True,
            message=f"Element {action} succeeded.",
            evidence={
                "selector": asdict(selector),
                "action": action,
                "element_name": metadata.get("name"),
                "control_type": metadata.get("control_type"),
            },
        )

    def _find_element(self, selector: UiSelector):
        auto = self._uia()
        root = self._foreground_control() or auto.GetRootControl()
        if root is None:
            return None

        if selector.automation_id:
            found = self._search_by_automation_id(root, selector)
            if found is not None:
                return found

        if selector.name and selector.match_mode == "exact":
            return self._search_exact(root, selector, auto)

        if selector.name and selector.match_mode in {"contains", "regex"}:
            return self._search_fuzzy(root, selector)

        return self._search_by_type_or_class(root, selector, auto)

    def _search_exact(self, root, selector: UiSelector, auto):
        search_kwargs: dict[str, Any] = {"searchDepth": selector.search_depth}
        if selector.name:
            search_kwargs["Name"] = selector.name
        if selector.class_name:
            search_kwargs["ClassName"] = selector.class_name
        if selector.control_type:
            control_type = self._control_type(auto, selector.control_type)
            if control_type is not None:
                search_kwargs["ControlType"] = control_type

        scope = root
        parent = selector.ancestor_name or selector.parent_name
        if parent:
            parent_control = root.Control(searchDepth=selector.search_depth, Name=parent)
            if parent_control.Exists(maxSearchSeconds=1):
                scope = parent_control

        element = scope.Control(**search_kwargs)
        if element.Exists(maxSearchSeconds=0.2):
            return element
        return None

    def _search_by_automation_id(self, root, selector: UiSelector):
        element = root.Control(
            searchDepth=selector.search_depth,
            AutomationId=selector.automation_id,
        )
        if element.Exists(maxSearchSeconds=0.5):
            return element
        return None

    def _search_fuzzy(self, root, selector: UiSelector):
        import re

        pattern = selector.name or ""
        regex = re.compile(pattern) if selector.match_mode == "regex" else None
        stack = [root]
        while stack:
            current = stack.pop()
            try:
                metadata = self.read_element_metadata(current)
            except Exception:
                metadata = None
            if metadata:
                name = metadata["name"]
                matched = (
                    regex.search(name) is not None
                    if regex is not None
                    else pattern.lower() in name.lower()
                )
                if matched and self._metadata_matches_selector(metadata, selector):
                    return current
            try:
                stack.extend(reversed(current.GetChildren()))
            except Exception:
                continue
        return None

    def _search_by_type_or_class(self, root, selector: UiSelector, auto):
        search_kwargs: dict[str, Any] = {"searchDepth": selector.search_depth}
        if selector.class_name:
            search_kwargs["ClassName"] = selector.class_name
        if selector.control_type:
            control_type = self._control_type(auto, selector.control_type)
            if control_type is not None:
                search_kwargs["ControlType"] = control_type
        if not search_kwargs:
            return None
        element = root.Control(**search_kwargs)
        if element.Exists(maxSearchSeconds=0.5):
            return element
        return None

    @staticmethod
    def _metadata_matches_selector(metadata: dict[str, Any], selector: UiSelector) -> bool:
        if selector.control_type:
            expected = selector.control_type.lower().replace(" ", "").removesuffix("control")
            actual = str(metadata.get("control_type", "")).lower().replace(" ", "").removesuffix("control")
            if expected not in actual and actual not in expected:
                return False
        if selector.class_name and selector.class_name.lower() not in str(metadata.get("class_name", "")).lower():
            return False
        return True

    def _live_element_usable(self, control: Any, selector: UiSelector) -> bool:
        if selector.must_be_enabled and not self.element_is_enabled(control):
            return False
        if selector.must_be_visible and not self.element_is_visible(control):
            return False
        return True

    def _foreground_control(self):
        auto = self._uia()
        handle = auto.GetForegroundWindow()
        if not handle:
            return None
        return auto.ControlFromHandle(handle)

    @staticmethod
    def _bounded_wait_seconds(wait_seconds: float | None) -> float:
        if wait_seconds is None:
            return DEFAULT_UIA_ELEMENT_WAIT_SECONDS
        return max(0.25, min(wait_seconds, DEFAULT_UIA_ELEMENT_WAIT_SECONDS))

    @staticmethod
    def _uia():
        if sys.platform != "win32":
            raise RuntimeError("UIAutomation requires Windows.")
        import uiautomation as auto

        return auto

    @staticmethod
    def _control_type(auto, raw: str):
        normalized = raw.strip().replace(" ", "")
        if normalized.lower().endswith("control"):
            normalized = normalized[:-7]
        mapping = {
            "TreeItem": auto.ControlType.TreeItemControl,
            "ListItem": auto.ControlType.ListItemControl,
            "Button": auto.ControlType.ButtonControl,
            "Edit": auto.ControlType.EditControl,
            "Text": auto.ControlType.TextControl,
            "Pane": auto.ControlType.PaneControl,
            "Window": auto.ControlType.WindowControl,
            "MenuItem": auto.ControlType.MenuItemControl,
        }
        return mapping.get(normalized) or mapping.get(raw.strip())
