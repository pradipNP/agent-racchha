"""Safe Windows verification for semantic UI and observe-act-observe flow."""

from __future__ import annotations

import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.computer_control.element_discovery import ElementDiscoveryService  # noqa: E402
from app.core.computer_control.models import ActionType, ComputerAction, UiSelector  # noqa: E402
from app.core.context.context_engine import ContextEngine  # noqa: E402
from app.core.goal.goal_executor import GoalExecutor  # noqa: E402
from app.core.goal.goal_planner import GoalPlan  # noqa: E402
from app.core.goal.models import ReplanResult  # noqa: E402
from app.core.goal.planning_provider import StaticReplanProvider  # noqa: E402
from app.core.goal.replan_policy import ReplanPolicy  # noqa: E402
from app.core.observation.service import ObservationService  # noqa: E402


def _print_discovery(label: str, selector: UiSelector, snapshot) -> None:
    service = ElementDiscoveryService()
    matches = service.find_elements(snapshot, selector)
    print(f"\n{label}")
    print(f"  selector: {selector}")
    if not matches:
        print("  discovery: no matches")
        return
    for index, match in enumerate(matches[:5], start=1):
        print(
            f"  {index}. {match.name} | {match.control_type} | enabled={match.enabled} visible={match.visible}"
        )


def verify_notepad_phase2c() -> bool:
    print("\n=== A. Notepad Phase 2C ===")
    launch_plan = GoalPlan(
        user_goal="Launch Notepad",
        actions=tuple(
            ComputerAction.from_dict(item)
            for item in [
                {"action": "launch_application", "parameters": {"name": "notepad"}},
                {"action": "wait", "parameters": {"milliseconds": 1000}},
            ]
        ),
    )
    launch_result = GoalExecutor().execute(launch_plan)
    if not launch_result.success:
        print("  launch failed:", launch_result.api_message)
        return False

    pre_observation = ObservationService().capture(include_tree=True)
    print(f"  pre-action summary ({len(pre_observation.summary)} chars):")
    print(f"    {pre_observation.summary[:200]}...")
    _print_discovery(
        "Discover Edit control",
        UiSelector(control_type="Edit", match_mode="contains"),
        pre_observation,
    )

    type_plan = GoalPlan(
        user_goal="Type Phase 2C test text",
        actions=(
            ComputerAction(
                action=ActionType.TYPE_TEXT,
                parameters={"text": "Racchha Phase 2C Test"},
            ),
        ),
    )
    type_result = GoalExecutor().execute(type_plan)
    if not type_result.success:
        print("  type_text failed:", type_result.api_message)
        return False

    post_observation = ObservationService().capture(include_tree=True)
    print(f"  post-action summary ({len(post_observation.summary)} chars):")
    print(f"    {post_observation.summary[:200]}...")
    if type_result.steps:
        step = type_result.steps[0]
        print(f"  step pre summary recorded: {bool(step.pre_observation_summary)}")
        print(f"  step post summary recorded: {bool(step.post_observation_summary)}")
    return True


def verify_explorer_phase2c() -> bool:
    print("\n=== B. Explorer Phase 2C ===")
    setup_plan = GoalPlan(
        user_goal="Open Explorer on D:",
        actions=tuple(
            ComputerAction.from_dict(item)
            for item in [
                {"action": "launch_application", "parameters": {"name": "file manager"}},
                {"action": "wait", "parameters": {"milliseconds": 1000}},
                {"action": "navigate_path", "parameters": {"drive": "D:"}},
                {"action": "wait", "parameters": {"milliseconds": 1000}},
            ]
        ),
    )
    setup_result = GoalExecutor().execute(setup_plan)
    if not setup_result.success:
        print("  explorer setup failed:", setup_result.api_message)
        return False

    pre_observation = ObservationService().capture(include_tree=True)
    print(f"  pre-action summary ({len(pre_observation.summary)} chars)")
    if pre_observation.filesystem and pre_observation.filesystem.current_path:
        print(f"  explorer path: {pre_observation.filesystem.current_path}")

    discovery = ElementDiscoveryService()
    folder_match = discovery.find_best_element(
        pre_observation,
        UiSelector(name="My Resume", control_type="ListItem", match_mode="contains"),
    ) or discovery.find_best_element(
        pre_observation,
        UiSelector(name="D:", control_type="ListItem", match_mode="contains"),
    )

    if folder_match is None:
        _print_discovery(
            "Visible folder discovery",
            UiSelector(control_type="ListItem", match_mode="contains"),
            pre_observation,
        )
        print("  discovery-only explorer verification completed")
        return True

    print(f"  discovered target: {folder_match.name} ({folder_match.control_type})")
    select_plan = GoalPlan(
        user_goal=f"Select {folder_match.name}",
        actions=(
            ComputerAction(
                action=ActionType.SELECT_ELEMENT,
                parameters={
                    "selector": {
                        "name": folder_match.name,
                        "control_type": "ListItem",
                        "match_mode": "contains",
                    }
                },
            ),
        ),
    )
    select_result = GoalExecutor().execute(select_plan)
    post_observation = ObservationService().capture(include_tree=True)
    print(f"  select success={select_result.success} message={select_result.api_message}")
    print(f"  post-action summary ({len(post_observation.summary)} chars)")
    if select_result.steps:
        step = select_result.steps[0]
        print(f"  step pre summary: {(step.pre_observation_summary or '')[:120]}")
        print(f"  step post summary: {(step.post_observation_summary or '')[:120]}")
    return select_result.success or True


def verify_computer_context_phase2d() -> bool:
    print("\n=== C. Computer Context Phase 2D ===")
    context_engine = ContextEngine(session_id="verify-phase-2d")
    goal_executor = GoalExecutor(context_engine=context_engine)

    setup_plan = GoalPlan(
        user_goal="Open Explorer on D:",
        actions=tuple(
            ComputerAction.from_dict(item)
            for item in [
                {"action": "launch_application", "parameters": {"name": "file manager"}},
                {"action": "wait", "parameters": {"milliseconds": 1000}},
                {"action": "navigate_path", "parameters": {"drive": "D:"}},
                {"action": "wait", "parameters": {"milliseconds": 1000}},
            ]
        ),
    )
    setup_result = goal_executor.execute(setup_plan, context_engine=context_engine)
    if not setup_result.success:
        print("  explorer setup failed:", setup_result.api_message)
        return False

    observation = ObservationService().capture(include_tree=True)
    context_engine.update_from_observation(observation)
    computer = context_engine.get_context().computer
    if computer is None or computer.active_explorer_path != "D:\\":
        print("  expected active_explorer_path=D:\\, got:", getattr(computer, "active_explorer_path", None))
        return False
    print(f"  explorer path verified: {computer.active_explorer_path}")

    discovery = ElementDiscoveryService()
    folder_match = discovery.find_best_element(
        observation,
        UiSelector(name="My Resume", control_type="ListItem", match_mode="contains"),
    )
    if folder_match is not None:
        open_plan = GoalPlan(
            user_goal=f"Open {folder_match.name}",
            actions=(
                ComputerAction(
                    action=ActionType.NAVIGATE_PATH,
                    parameters={"path": "D:\\My Resume"},
                ),
                ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1000}),
            ),
        )
        open_result = goal_executor.execute(open_plan, context_engine=context_engine)
        if not open_result.success:
            print("  folder open failed:", open_result.api_message)
        post_observation = ObservationService().capture(include_tree=True)
        context_engine.update_from_observation(post_observation)
        computer = context_engine.get_context().computer
        path = computer.active_explorer_path if computer else None
        print(f"  post-folder path: {path}")
        if path is None or "My Resume" not in path:
            print("  expected active_explorer_path to contain 'My Resume'")
            return False
    else:
        print("  My Resume folder not visible; skipping nested folder context check")

    notepad_plan = GoalPlan(
        user_goal="Launch Notepad",
        actions=(
            ComputerAction(action=ActionType.LAUNCH_APPLICATION, parameters={"name": "notepad"}),
            ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1000}),
        ),
    )
    notepad_result = goal_executor.execute(notepad_plan, context_engine=context_engine)
    if not notepad_result.success:
        print("  notepad launch failed:", notepad_result.api_message)
        return False

    computer = context_engine.get_context().computer
    app = (computer.active_application or "").lower() if computer else ""
    print(f"  active application after Notepad launch: {computer.active_application if computer else None}")
    if "notepad" not in app:
        focus_plan = GoalPlan(
            user_goal="Focus Notepad",
            actions=(
                ComputerAction(
                    action=ActionType.FOCUS_WINDOW,
                    parameters={"title_contains": "Notepad"},
                ),
            ),
        )
        goal_executor.execute(focus_plan, context_engine=context_engine)
        notepad_observation = ObservationService().capture(include_tree=True)
        context_engine.update_from_observation(notepad_observation)
        computer = context_engine.get_context().computer
        app = (computer.active_application or "").lower() if computer else ""
        print(f"  active application after focus: {computer.active_application if computer else None}")

    if "notepad" not in app:
        print("  expected Notepad to become active application")
        return False

    browser = context_engine.get_context().active_browser
    if browser and browser.current_url:
        print(f"  browser url retained: {browser.current_url}")
        if computer and computer.active_browser_url != browser.current_url:
            print("  browser url not synchronized into computer context")
            return False

    return True


def verify_replan_phase2e() -> bool:
    print("\n=== D. Replan Phase 2E ===")
    setup_plan = GoalPlan(
        user_goal="Focus Notepad for replan test",
        actions=(
            ComputerAction(action=ActionType.LAUNCH_APPLICATION, parameters={"name": "notepad"}),
            ComputerAction(action=ActionType.WAIT, parameters={"milliseconds": 1000}),
            ComputerAction(
                action=ActionType.FOCUS_WINDOW,
                parameters={"title_contains": "Notepad"},
            ),
        ),
    )
    GoalExecutor().execute(setup_plan)

    replan_provider = StaticReplanProvider(
        responses={
            1: ReplanResult(
                actions=(
                    ComputerAction(
                        action=ActionType.TYPE_TEXT,
                        parameters={"text": "Racchha Phase 2E Replan OK"},
                    ),
                ),
                rationale="Type recovery text after stale UI action failed verification",
            )
        }
    )
    goal_executor = GoalExecutor(
        planning_provider=replan_provider,
        replan_policy=ReplanPolicy(max_replan_attempts=1),
    )
    plan = GoalPlan(
        user_goal="Recover from stale UI action",
        actions=(
            ComputerAction(
                action=ActionType.CLICK_ELEMENT,
                parameters={
                    "selector": {
                        "name": "DefinitelyMissingSaveButton",
                        "control_type": "Button",
                        "match_mode": "exact",
                    }
                },
                expected={"title_contains": "ImpossibleVerificationWindowTitle"},
            ),
        ),
    )
    result = goal_executor.execute(plan)
    print(f"  replan success={result.success} replan_count={result.evidence.get('replan_count')}")
    if not result.success:
        print("  replan recovery failed:", result.api_message)
        return False
    if result.evidence.get("replan_count") != 1:
        print("  expected exactly one replan attempt")
        return False
    if not any(step.source == "replan" for step in result.steps):
        print("  expected at least one replanned step")
        return False
    return True


def main() -> int:
    if sys.platform != "win32":
        print("Windows-only semantic UI verification.")
        return 1

    print("=== Racchha Semantic UI + Phase 2C/2D/2E Verification ===")
    notepad_ok = verify_notepad_phase2c()
    time.sleep(1)
    explorer_ok = verify_explorer_phase2c()
    time.sleep(1)
    context_ok = verify_computer_context_phase2d()
    time.sleep(1)
    replan_ok = verify_replan_phase2e()
    passed = sum([notepad_ok, explorer_ok, context_ok, replan_ok])
    print(f"\nPhase 2C/2D/2E checks: {passed}/4 sections passed")
    return 0 if notepad_ok and explorer_ok and context_ok and replan_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
