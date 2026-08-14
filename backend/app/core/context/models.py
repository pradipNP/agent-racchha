"""Session context data models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.core.task.models import Task


@dataclass(frozen=True, slots=True)
class ComputerContext:
    """Compact semantic state of the user's Windows desktop."""

    active_application: str | None = None
    active_window_title: str | None = None
    active_explorer_path: str | None = None
    active_browser_url: str | None = None
    active_browser_title: str | None = None
    last_action: str | None = None
    last_action_result: str | None = None
    last_action_target: str | None = None
    last_observation_summary: str | None = None
    selected_element_name: str | None = None


@dataclass(frozen=True, slots=True)
class GoalContext:
    """Compact state for the currently running or most recent goal."""

    active_goal: str | None = None
    goal_status: str | None = None
    completed_steps: int = 0
    total_steps: int = 0


@dataclass(frozen=True, slots=True)
class BrowserContext:
    """Active Racchha-controlled browser session metadata."""

    debug_port: int
    profile_dir: str
    current_url: str | None = None
    last_search_query: str | None = None
    last_action: str | None = None
    verified: bool = False


@dataclass(frozen=True, slots=True)
class ConversationTurn:
    """One user/assistant exchange within the active session."""

    user_message: str
    assistant_message: str
    mode: str
    canonical_command: str | None
    referent: str | None
    timestamp: datetime


@dataclass(frozen=True, slots=True)
class SessionContext:
    """Immutable snapshot of the current in-memory session state."""

    session_id: str
    last_normalized_command: str | None
    last_plugin_executed: str | None
    last_application_referenced: str | None
    timestamp: datetime | None
    recent_turns: tuple[ConversationTurn, ...] = ()
    last_user_utterance: str | None = None
    last_assistant_message: str | None = None
    last_intent_mode: str | None = None
    last_referent: str | None = None
    active_task: Task | None = None
    active_task_id: str | None = None
    active_browser: BrowserContext | None = None
    computer: ComputerContext | None = None
    active_goal: GoalContext | None = None
