"""Dispatch validated computer actions to sub-controllers."""

from __future__ import annotations

import time
from dataclasses import asdict
from typing import Callable

from app.core.computer_control.action_validator import validate_action
from app.core.computer_control.app_launcher import ApplicationLauncher
from app.core.computer_control.element_discovery import ElementDiscoveryService
from app.core.computer_control.filesystem_controller import FilesystemController
from app.core.computer_control.input_controller import InputController
from app.core.computer_control.models import ActionResult, ActionType, ComputerAction, UiSelector
from app.core.computer_control.uia_controller import UiaController
from app.core.computer_control.window_manager import WindowManager
from app.core.logger.logger import get_logger
from app.core.observation.models import ObservationSnapshot
from app.core.observation.service import ObservationService


class ActionExecutor:
    """Execute one validated computer action."""

    def __init__(
        self,
        *,
        app_launcher: ApplicationLauncher | None = None,
        window_manager: WindowManager | None = None,
        input_controller: InputController | None = None,
        uia_controller: UiaController | None = None,
        filesystem_controller: FilesystemController | None = None,
        observation_service: ObservationService | None = None,
        element_discovery: ElementDiscoveryService | None = None,
    ) -> None:
        self._logger = get_logger(__name__)
        self._apps = app_launcher or ApplicationLauncher()
        self._windows = window_manager or WindowManager()
        self._input = input_controller or InputController()
        self._uia = uia_controller or UiaController()
        self._filesystem = filesystem_controller or FilesystemController()
        self._observation = observation_service or ObservationService()
        self._discovery = element_discovery or ElementDiscoveryService()

    def execute(
        self,
        action: ComputerAction,
        *,
        observation: ObservationSnapshot | None = None,
    ) -> ActionResult:
        validate_action(action)
        self._logger.info("Executing computer action: %s", action.action)

        if action.action == ActionType.LAUNCH_APPLICATION:
            return self._apps.launch(_require(action.parameters, "name"))

        if action.action == ActionType.FOCUS_WINDOW:
            return self._windows.focus(**self._window_kwargs(action.parameters))

        if action.action == ActionType.MINIMIZE_WINDOW:
            return self._windows.minimize(**self._window_kwargs(action.parameters))

        if action.action == ActionType.MAXIMIZE_WINDOW:
            return self._windows.maximize(**self._window_kwargs(action.parameters))

        if action.action == ActionType.RESTORE_WINDOW:
            return self._windows.restore(**self._window_kwargs(action.parameters))

        if action.action == ActionType.CLOSE_WINDOW:
            return self._windows.close(**self._window_kwargs(action.parameters))

        if action.action == ActionType.PRESS_KEY:
            return self._input.press_key(_require(action.parameters, "key"))

        if action.action == ActionType.HOTKEY:
            keys = action.parameters.get("keys", [])
            return self._input.hotkey(list(keys))

        if action.action == ActionType.TYPE_TEXT:
            selector_raw = action.parameters.get("selector")
            if isinstance(selector_raw, dict):
                focus_result = self._execute_semantic_element_action(
                    UiSelector.from_dict(selector_raw),
                    self._uia.click_element,
                    observation=observation,
                )
                if not focus_result.success:
                    return focus_result
            return self._input.type_text(_require(action.parameters, "text"))

        if action.action == ActionType.CLICK_ELEMENT:
            return self._execute_semantic_element_action(
                UiSelector.from_dict(action.parameters["selector"]),
                self._uia.click_element,
                observation=observation,
            )

        if action.action == ActionType.DOUBLE_CLICK_ELEMENT:
            return self._execute_semantic_element_action(
                UiSelector.from_dict(action.parameters["selector"]),
                self._uia.double_click_element,
                observation=observation,
            )

        if action.action == ActionType.RIGHT_CLICK_ELEMENT:
            return self._execute_semantic_element_action(
                UiSelector.from_dict(action.parameters["selector"]),
                self._uia.right_click_element,
                observation=observation,
            )

        if action.action == ActionType.SELECT_ELEMENT:
            return self._execute_semantic_element_action(
                UiSelector.from_dict(action.parameters["selector"]),
                self._uia.select_element,
                observation=observation,
            )

        if action.action == ActionType.SCROLL:
            selector_raw = action.parameters.get("selector")
            amount = int(action.parameters.get("amount", 1))
            if isinstance(selector_raw, dict):
                selector = UiSelector.from_dict(selector_raw)
                return self._execute_semantic_element_action(
                    selector,
                    lambda refined: self._uia.scroll(amount, refined),
                    observation=observation,
                )
            return self._uia.scroll(amount, None)

        if action.action == ActionType.NAVIGATE_PATH:
            return self._filesystem.navigate_path(
                path=action.parameters.get("path"),
                drive=action.parameters.get("drive"),
            )

        if action.action == ActionType.INSPECT_UI:
            snapshot = observation or self._observation.capture(include_tree=True)
            return ActionResult(
                success=bool(snapshot.summary or snapshot.ui_tree),
                message="UI inspected." if snapshot.summary else "UI inspection returned no data.",
                evidence={
                    "observation": snapshot.ui,
                    "summary": snapshot.summary,
                    "scope": str(action.parameters.get("scope", "foreground")),
                },
            )

        if action.action == ActionType.WAIT:
            milliseconds = int(action.parameters.get("milliseconds", action.parameters.get("ms", 500)))
            time.sleep(milliseconds / 1000.0)
            return ActionResult(success=True, message="Wait completed.", evidence={"milliseconds": milliseconds})

        if action.action == ActionType.BROWSER_ACTION:
            return ActionResult(
                success=False,
                message="browser_action is reserved for future Chrome delegation.",
            )

        return ActionResult(success=False, message=f"Unhandled action: {action.action}")

    def _execute_semantic_element_action(
        self,
        selector: UiSelector,
        perform: Callable[[UiSelector], ActionResult],
        *,
        observation: ObservationSnapshot | None = None,
    ) -> ActionResult:
        if observation is None:
            observation = self._observation.capture(include_tree=True)

        discovered = self._discovery.find_best_element(observation, selector)
        if discovered is None:
            return ActionResult(
                success=False,
                message="Semantic UI discovery found no matching element.",
                evidence={
                    "selector": asdict(selector),
                    "observation_summary": observation.summary,
                    "collector_failures": list(observation.collector_failures),
                },
            )

        refined = self._discovery.refine_selector(selector, discovered)
        result = perform(refined)
        if not result.success:
            return ActionResult(
                success=False,
                message=result.message,
                evidence={
                    **result.evidence,
                    "discovered_element": {
                        "name": discovered.name,
                        "control_type": discovered.control_type,
                        "automation_id": discovered.automation_id,
                    },
                    "observation_summary": observation.summary,
                },
            )
        return ActionResult(
            success=True,
            message=result.message,
            evidence={
                **result.evidence,
                "discovered_element": {
                    "name": discovered.name,
                    "control_type": discovered.control_type,
                    "automation_id": discovered.automation_id,
                },
            },
        )

    @staticmethod
    def _window_kwargs(parameters: dict) -> dict:
        return {
            "title_contains": parameters.get("title_contains") or parameters.get("name") or parameters.get("target"),
            "process_name": parameters.get("process_name"),
        }


def _require(parameters: dict, key: str) -> str:
    value = parameters.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing parameter '{key}'.")
    return value.strip()
