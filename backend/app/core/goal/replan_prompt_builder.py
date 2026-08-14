"""Prompt construction for bounded goal replanning."""

from __future__ import annotations

import json

from app.core.context.models import SessionContext
from app.core.goal.models import ReplanRequest
from app.core.intent.prompt_builder import (
    _format_browser_context_section,
    _format_computer_context_section,
    _format_goal_context_section,
    _serialize_computer_context,
    _serialize_goal_context,
)


def _serialize_action(action) -> dict:
    return {
        "action": action.action.value,
        "parameters": dict(action.parameters),
        "expected": dict(action.expected),
        "description": action.description,
    }


def _serialize_step(step) -> dict:
    return {
        "action": step.action,
        "description": step.description,
        "success": step.success,
        "verified": step.verified,
        "message": step.message,
        "source": step.source,
        "replan_attempt": step.replan_attempt,
        "pre_observation_summary": step.pre_observation_summary,
        "post_observation_summary": step.post_observation_summary,
        "evidence": step.evidence,
    }


def build_goal_replan_prompt(
    request: ReplanRequest,
    *,
    session_context: SessionContext | None = None,
) -> str:
    """Build the instruction prompt for Gemini goal recovery replanning."""
    context = session_context
    context_sections = "\n\n".join(
        [
            _format_computer_context_section(context.computer if context else None),
            _format_browser_context_section(
                context.active_browser if context else None,
                context.computer if context else None,
            ),
            _format_goal_context_section(context.active_goal if context else None),
        ]
    )
    context_payload = {
        "computer": _serialize_computer_context(context.computer if context else None),
        "active_goal": _serialize_goal_context(context.active_goal if context else None),
    }

    payload = {
        "user_goal": request.user_goal,
        "replan_attempt": request.replan_attempt,
        "failed_action": _serialize_action(request.failed_action),
        "failed_step": _serialize_step(request.failed_step),
        "completed_steps": [_serialize_step(step) for step in request.completed_steps],
        "remaining_actions": [_serialize_action(action) for action in request.remaining_actions],
        "current_observation_summary": request.observation.summary,
        "session_context": context_payload,
    }

    return f"""You are Racchha AI recovery planner for Windows computer goals.

A validated goal action failed or did not verify. Propose ONLY the remaining recovery
actions needed to complete the user's goal from the current observed state.

You must NEVER emit shell, PowerShell, CMD, Python, subprocess, coordinates, pyautogui,
arbitrary executables, or unvalidated action types.

Return ONLY valid JSON with this exact shape:
{{
  "rationale": "Brief reason for the recovery approach",
  "goal_actions": [
    {{
      "action": "click_element",
      "parameters": {{"selector": {{"name": "Save", "control_type": "Button", "match_mode": "exact"}}}},
      "expected": {{}},
      "description": "Retry Save with exact match"
    }}
  ]
}}

Allowed action types:
- launch_application, focus_window, minimize_window, maximize_window, close_window, restore_window
- press_key, hotkey, type_text
- click_element, double_click_element, right_click_element, select_element
- scroll, navigate_path, inspect_ui, wait

Rules:
1. Return only actions still needed from the CURRENT state — do not repeat completed steps.
2. Use the current observation summary and computer context to choose better selectors or paths.
3. Prefer safer recovery such as focus_window, wait, inspect_ui, then retry semantic UI action.
4. If recovery is not possible from current context, return an empty goal_actions array and explain in rationale.
5. Never invent shell commands or coordinates.
6. goal_actions must contain at most 5 actions.
7. Use semantic selectors only for UI actions.

Failure context:
{json.dumps(payload, indent=2)}

{context_sections}

Current observation summary:
{json.dumps(request.observation.summary)}

Respond with JSON only. No markdown or prose outside the JSON object.
"""
