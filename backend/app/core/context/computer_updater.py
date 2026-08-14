"""Derive compact computer context from observations and action results."""

from __future__ import annotations

from app.core.computer_control.models import ActionResult, ActionType, ComputerAction
from app.core.context.models import BrowserContext, ComputerContext
from app.core.observation.models import ObservationSnapshot

_EXPLORER_PROCESSES = {"explorer.exe", "explorer"}


def merge_computer_context(
    *,
    previous: ComputerContext | None,
    observation: ObservationSnapshot,
    browser: BrowserContext | None = None,
    action: ComputerAction | None = None,
    result: ActionResult | None = None,
    verified: bool | None = None,
) -> ComputerContext:
    """Build an updated ComputerContext without inventing unknown state."""
    base = previous or ComputerContext()
    foreground = observation.foreground

    active_application = base.active_application
    active_window_title = base.active_window_title
    active_explorer_path = base.active_explorer_path
    active_browser_url = base.active_browser_url
    active_browser_title = base.active_browser_title
    selected_element_name = base.selected_element_name

    if foreground is not None:
        if foreground.process_name:
            active_application = foreground.process_name
        if foreground.title:
            active_window_title = foreground.title

        process = (foreground.process_name or "").lower()
        if process in _EXPLORER_PROCESSES or "explorer" in (foreground.title or "").lower():
            if observation.filesystem and observation.filesystem.current_path:
                active_explorer_path = observation.filesystem.current_path
        elif process in {"chrome.exe", "chrome"}:
            active_browser_title = foreground.title or active_browser_title
            if browser and browser.current_url:
                active_browser_url = browser.current_url

    if browser is not None:
        if browser.current_url:
            active_browser_url = browser.current_url
        if browser.last_search_query and not active_browser_title:
            active_browser_title = browser.last_search_query

    if action is not None and result is not None:
        target = _action_target(action, result)
        if target:
            selected_element_name = target

        if action.action == ActionType.NAVIGATE_PATH:
            path = result.evidence.get("path") or action.parameters.get("path") or action.parameters.get("drive")
            if isinstance(path, str) and path.strip():
                active_explorer_path = path.strip()
        elif action.action == ActionType.LAUNCH_APPLICATION:
            app = action.parameters.get("name")
            if isinstance(app, str) and app.strip():
                active_application = app.strip().lower()
                if app.strip().lower() in {"explorer", "file manager", "file explorer"}:
                    pass

        discovered = result.evidence.get("discovered_element")
        if isinstance(discovered, dict) and discovered.get("name"):
            selected_element_name = str(discovered["name"])

    last_action = action.action.value if action is not None else base.last_action
    last_action_target = _action_target(action, result) if action and result else base.last_action_target
    last_action_result = base.last_action_result
    if verified is not None:
        if not result or not result.success:
            last_action_result = "failed"
        else:
            last_action_result = "verified" if verified else "failed"
    elif result is not None:
        last_action_result = "success" if result.success else "failed"

    summary = observation.summary.strip() if observation.summary else base.last_observation_summary

    return ComputerContext(
        active_application=active_application,
        active_window_title=active_window_title,
        active_explorer_path=active_explorer_path,
        active_browser_url=active_browser_url,
        active_browser_title=active_browser_title,
        last_action=last_action,
        last_action_result=last_action_result,
        last_action_target=last_action_target,
        last_observation_summary=summary or base.last_observation_summary,
        selected_element_name=selected_element_name,
    )


def _action_target(action: ComputerAction | None, result: ActionResult | None) -> str | None:
    if action is None or result is None:
        return None

    discovered = result.evidence.get("discovered_element")
    if isinstance(discovered, dict) and discovered.get("name"):
        return str(discovered["name"])

    if action.action == ActionType.NAVIGATE_PATH:
        path = result.evidence.get("path") or action.parameters.get("path") or action.parameters.get("drive")
        return str(path).strip() if path else None

    if action.action == ActionType.LAUNCH_APPLICATION:
        name = action.parameters.get("name")
        return str(name).strip() if isinstance(name, str) else None

    if action.action == ActionType.TYPE_TEXT:
        text = action.parameters.get("text")
        if isinstance(text, str) and text.strip():
            return text.strip()[:80]

    selector = action.parameters.get("selector")
    if isinstance(selector, dict) and selector.get("name"):
        return str(selector["name"]).strip()

    return None
