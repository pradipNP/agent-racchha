"""Phase 2D tests for computer context derivation and session updates."""

from __future__ import annotations

from app.core.computer_control.models import ActionResult, ActionType, ComputerAction
from app.core.context.computer_updater import merge_computer_context
from app.core.context.context_engine import ContextEngine
from app.core.context.models import BrowserContext, ComputerContext
from app.core.intent.prompt_builder import build_intent_resolution_prompt
from app.core.observation.models import FilesystemContext, ObservationSnapshot, WindowInfo


def _explorer_observation(*, path: str | None, title: str = "D:") -> ObservationSnapshot:
    return ObservationSnapshot(
        foreground=WindowInfo(
            hwnd=1,
            title=title,
            process_name="explorer.exe",
            is_foreground=True,
        ),
        filesystem=FilesystemContext(current_path=path, source="address_bar"),
        summary=f"Explorer foreground at {path or 'unknown'}",
    )


def test_computer_context_defaults() -> None:
    context = ComputerContext()
    assert context.active_application is None
    assert context.active_explorer_path is None
    assert context.last_action_result is None


def test_merge_explorer_observation_updates_path() -> None:
    observation = _explorer_observation(path="D:\\")
    updated = merge_computer_context(previous=None, observation=observation)

    assert updated.active_application == "explorer.exe"
    assert updated.active_window_title == "D:"
    assert updated.active_explorer_path == "D:\\"
    assert updated.last_observation_summary == "Explorer foreground at D:\\"


def test_merge_explorer_observation_preserves_path_when_unknown() -> None:
    previous = ComputerContext(active_explorer_path="D:\\My Resume")
    observation = ObservationSnapshot(
        foreground=WindowInfo(
            hwnd=1,
            title="Notepad",
            process_name="notepad.exe",
            is_foreground=True,
        ),
        summary="Notepad foreground",
    )

    updated = merge_computer_context(previous=previous, observation=observation)

    assert updated.active_application == "notepad.exe"
    assert updated.active_explorer_path == "D:\\My Resume"


def test_merge_chrome_observation_and_browser_context() -> None:
    previous = ComputerContext(active_explorer_path="D:\\")
    observation = ObservationSnapshot(
        foreground=WindowInfo(
            hwnd=2,
            title="YouTube",
            process_name="chrome.exe",
            is_foreground=True,
        ),
        summary="Chrome foreground",
    )
    browser = BrowserContext(
        debug_port=9222,
        profile_dir="C:\\tmp\\chrome",
        current_url="https://www.youtube.com/",
        verified=True,
    )

    updated = merge_computer_context(
        previous=previous,
        observation=observation,
        browser=browser,
    )

    assert updated.active_application == "chrome.exe"
    assert updated.active_browser_title == "YouTube"
    assert updated.active_browser_url == "https://www.youtube.com/"
    assert updated.active_explorer_path == "D:\\"


def test_merge_notepad_observation() -> None:
    observation = ObservationSnapshot(
        foreground=WindowInfo(
            hwnd=3,
            title="Untitled - Notepad",
            process_name="Notepad.exe",
            is_foreground=True,
        ),
        summary="Notepad foreground",
    )

    updated = merge_computer_context(previous=None, observation=observation)

    assert updated.active_application == "Notepad.exe"
    assert updated.active_window_title == "Untitled - Notepad"


def test_merge_records_last_action_on_success() -> None:
    observation = _explorer_observation(path="D:\\My Resume", title="My Resume")
    action = ComputerAction(
        action=ActionType.NAVIGATE_PATH,
        parameters={"path": "D:\\My Resume"},
    )
    result = ActionResult(
        success=True,
        message="Opened folder.",
        evidence={"path": "D:\\My Resume"},
    )

    updated = merge_computer_context(
        previous=ComputerContext(active_explorer_path="D:\\"),
        observation=observation,
        action=action,
        result=result,
        verified=True,
    )

    assert updated.last_action == "navigate_path"
    assert updated.last_action_result == "verified"
    assert updated.last_action_target == "D:\\My Resume"
    assert updated.active_explorer_path == "D:\\My Resume"


def test_merge_records_last_action_on_failure() -> None:
    observation = _explorer_observation(path="D:\\")
    action = ComputerAction(
        action=ActionType.SELECT_ELEMENT,
        parameters={"selector": {"name": "Missing", "control_type": "ListItem"}},
    )
    result = ActionResult(success=False, message="Element not found.")

    updated = merge_computer_context(
        previous=ComputerContext(),
        observation=observation,
        action=action,
        result=result,
        verified=False,
    )

    assert updated.last_action == "select_element"
    assert updated.last_action_result == "failed"


def test_context_engine_update_from_observation() -> None:
    engine = ContextEngine(session_id="computer-context")
    snapshot = engine.update_from_observation(_explorer_observation(path="D:\\"))
    computer = snapshot.computer

    assert computer is not None
    assert computer.active_explorer_path == "D:\\"
    assert computer.active_application == "explorer.exe"


def test_context_engine_active_goal_lifecycle() -> None:
    engine = ContextEngine(session_id="goal-context")

    running = engine.set_active_goal(
        active_goal="Open D drive",
        goal_status="running",
        completed_steps=1,
        total_steps=3,
    )
    assert running.active_goal is not None
    assert running.active_goal.active_goal == "Open D drive"
    assert running.active_goal.goal_status == "running"

    cleared = engine.clear_active_goal()
    assert cleared.active_goal is None


def test_context_engine_browser_sync_updates_computer_context() -> None:
    engine = ContextEngine(session_id="browser-sync")
    engine.set_browser_context(
        debug_port=9222,
        profile_dir="C:\\tmp\\profile",
        current_url="https://www.youtube.com/",
        verified=True,
    )

    context = engine.get_context()
    assert context.computer is not None
    assert context.computer.active_browser_url == "https://www.youtube.com/"


def test_context_engine_clear_resets_computer_and_goal() -> None:
    engine = ContextEngine(session_id="clear-context")
    engine.update_from_observation(_explorer_observation(path="D:\\"))
    engine.set_active_goal(active_goal="Test", goal_status="running", total_steps=1)

    engine.clear()
    context = engine.get_context()

    assert context.computer is None
    assert context.active_goal is None


def test_prompt_resolves_follow_up_references_from_computer_context() -> None:
    engine = ContextEngine(session_id="follow-up-context")
    engine.set_computer_context(
        ComputerContext(
            active_application="explorer.exe",
            active_explorer_path="D:\\My Resume",
            last_action="navigate_path",
            last_action_result="verified",
        )
    )
    prompt = build_intent_resolution_prompt(
        utterance="Usme resume file kholo",
        context=engine.get_context(),
        available_commands=["open notepad"],
    )

    assert "D:\\My Resume" in prompt
    assert "Us folder" in prompt or "usme" in prompt.lower()


def test_prompt_requests_clarification_when_explorer_path_unknown() -> None:
    prompt = build_intent_resolution_prompt(
        utterance="Us folder me file kholo",
        context=ContextEngine(session_id="clarify-context").get_context(),
        available_commands=["open notepad"],
    )

    assert 'mode="clarify"' in prompt
    assert "active_explorer_path is null" in prompt
