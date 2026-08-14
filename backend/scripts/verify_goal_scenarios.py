"""Manual integration checks for Phase 0+1 goal execution on Windows."""

from __future__ import annotations

import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.computer_control.models import ActionType, ComputerAction  # noqa: E402
from app.core.goal.goal_executor import GoalExecutor  # noqa: E402
from app.core.goal.goal_planner import GoalPlan  # noqa: E402


def run_plan(name: str, actions: list[dict]) -> bool:
    plan = GoalPlan(
        user_goal=name,
        actions=tuple(ComputerAction.from_dict(item) for item in actions),
    )
    result = GoalExecutor().execute(plan)
    print(f"[{name}] success={result.success} message={result.api_message}")
    for step in result.steps:
        print(f"  - {step.action}: verified={step.verified} {step.message}")
    return result.success


def main() -> int:
    if sys.platform != "win32":
        print("Windows-only integration script.")
        return 1

    scenarios = [
        (
            "Notepad kholo",
            [{"action": "launch_application", "parameters": {"name": "notepad"}}],
        ),
        (
            "Notepad kholo aur likho Hello Gurubhai",
            [
                {"action": "launch_application", "parameters": {"name": "notepad"}},
                {"action": "wait", "parameters": {"milliseconds": 800}},
                {"action": "type_text", "parameters": {"text": "Hello Gurubhai"}},
            ],
        ),
        (
            "Notepad ko minimize karo",
            [
                {"action": "launch_application", "parameters": {"name": "notepad"}},
                {"action": "wait", "parameters": {"milliseconds": 800}},
                {"action": "minimize_window", "parameters": {"title_contains": "Notepad"}},
            ],
        ),
        (
            "File Manager kholo",
            [{"action": "launch_application", "parameters": {"name": "file manager"}}],
        ),
        (
            "D drive kholo",
            [{"action": "navigate_path", "parameters": {"drive": "D:"}}],
        ),
    ]

    resume_folder = Path("D:/My Resume")
    if resume_folder.exists():
        scenarios.append(
            (
                "D drive me My Resume folder kholo",
                [{"action": "navigate_path", "parameters": {"path": str(resume_folder)}}],
            )
        )
    else:
        print("Skipping My Resume scenario — D:/My Resume does not exist on this machine.")

    passed = 0
    for name, actions in scenarios:
        if run_plan(name, actions):
            passed += 1
        time.sleep(1)

    print(f"\nReal-world checks: {passed}/{len(scenarios)} passed")
    return 0 if passed == len(scenarios) else 1


if __name__ == "__main__":
    raise SystemExit(main())
