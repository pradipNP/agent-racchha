"""Verify computer action outcomes against expected state."""

from __future__ import annotations

from app.core.computer_control.models import ActionResult, ActionType, ComputerAction
from app.core.observation.models import ObservationSnapshot, foreground_title


class GoalActionVerifier:
    """Verify action results using post-action observation and action evidence."""

    def verify(
        self,
        action: ComputerAction,
        result: ActionResult,
        observation: ObservationSnapshot,
    ) -> bool:
        if not result.success:
            return False

        expected = action.expected
        if not expected:
            return self._default_verify(action, result, observation)

        if expected.get("success") is False:
            return False

        if "application" in expected:
            launched = str(result.evidence.get("application", "")).lower()
            if launched != str(expected["application"]).lower():
                return False

        if "title_contains" in expected:
            needle = str(expected["title_contains"]).lower()
            title = foreground_title(observation).lower()
            if needle not in title:
                return False

        if "path" in expected:
            expected_path = str(expected["path"]).lower()
            filesystem_path = (
                observation.filesystem.current_path.lower()
                if observation.filesystem and observation.filesystem.current_path
                else ""
            )
            opened = str(result.evidence.get("path", "")).lower()
            if expected_path not in filesystem_path and expected_path not in opened:
                return False

        if "text_typed" in expected:
            if not result.evidence.get("text_length"):
                return False

        return True

    def _default_verify(
        self,
        action: ComputerAction,
        result: ActionResult,
        observation: ObservationSnapshot,
    ) -> bool:
        if action.action == ActionType.LAUNCH_APPLICATION:
            app = str(action.parameters.get("name", "")).lower()
            if app in {"explorer", "file manager", "file explorer"}:
                title = foreground_title(observation).lower()
                return "explorer" in title or bool(result.success)
            return bool(result.success)

        if action.action == ActionType.RESTORE_WINDOW:
            if observation.foreground and observation.foreground.window_state:
                return observation.foreground.window_state != "minimized"
            return bool(result.success)

        if action.action in {
            ActionType.FOCUS_WINDOW,
            ActionType.MINIMIZE_WINDOW,
            ActionType.MAXIMIZE_WINDOW,
            ActionType.CLOSE_WINDOW,
        }:
            return bool(result.success)

        if action.action == ActionType.NAVIGATE_PATH:
            expected_path = str(
                action.parameters.get("path")
                or action.parameters.get("drive")
                or result.evidence.get("path")
                or ""
            ).lower()
            if observation.filesystem and observation.filesystem.current_path:
                current = observation.filesystem.current_path.lower()
                if expected_path and expected_path.replace("\\", "") in current.replace("\\", ""):
                    return True
            return bool(result.evidence.get("path"))

        if action.action == ActionType.TYPE_TEXT:
            return bool(result.evidence.get("text_length"))

        if action.action == ActionType.INSPECT_UI:
            return bool(result.evidence.get("observation") or result.evidence.get("summary"))

        if action.action in {
            ActionType.CLICK_ELEMENT,
            ActionType.DOUBLE_CLICK_ELEMENT,
            ActionType.RIGHT_CLICK_ELEMENT,
            ActionType.SELECT_ELEMENT,
        }:
            return bool(result.evidence.get("discovered_element")) and bool(result.success)

        return bool(result.success)
