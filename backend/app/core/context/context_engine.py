"""In-memory session context engine for the current Racchha AI session."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, datetime

from app.core.computer_control.models import ActionResult, ComputerAction
from app.core.context.computer_updater import merge_computer_context
from app.core.context.models import (
    BrowserContext,
    ComputerContext,
    ConversationTurn,
    GoalContext,
    SessionContext,
)
from app.core.logger.logger import get_logger
from app.core.observation.models import ObservationSnapshot
from app.core.task.models import Task

MAX_RECENT_TURNS = 8


class ContextEngine:
    """
    Maintains short-lived session state for the active assistant session.

    State lives in process memory only — no database or disk persistence.
    """

    def __init__(self, session_id: str | None = None) -> None:
        self._session_id = session_id or str(uuid.uuid4())
        self._last_normalized_command: str | None = None
        self._last_plugin_executed: str | None = None
        self._last_application_referenced: str | None = None
        self._timestamp: datetime | None = None
        self._recent_turns: list[ConversationTurn] = []
        self._last_user_utterance: str | None = None
        self._last_assistant_message: str | None = None
        self._last_intent_mode: str | None = None
        self._last_referent: str | None = None
        self._active_task: Task | None = None
        self._active_task_id: str | None = None
        self._active_browser: BrowserContext | None = None
        self._computer: ComputerContext | None = None
        self._active_goal: GoalContext | None = None
        self._logger = get_logger(__name__)

    @property
    def session_id(self) -> str:
        return self._session_id

    def update(
        self,
        *,
        normalized_command: str,
        plugin_executed: str,
        application_referenced: str,
    ) -> SessionContext:
        """Record the outcome of the most recently processed command."""
        self._last_normalized_command = normalized_command
        self._last_plugin_executed = plugin_executed
        self._last_application_referenced = application_referenced
        self._timestamp = datetime.now(UTC)

        self._logger.info(
            "Context updated: session=%s command=%s plugin=%s application=%s",
            self._session_id,
            normalized_command,
            plugin_executed,
            application_referenced,
        )

        return self.get_context()

    def record_interaction(
        self,
        *,
        user_message: str,
        assistant_message: str,
        mode: str,
        canonical_command: str | None = None,
        referent: str | None = None,
        normalized_command: str | None = None,
        plugin_executed: str | None = None,
        application_referenced: str | None = None,
    ) -> SessionContext:
        """Append a conversational turn and refresh short-term session metadata."""
        now = datetime.now(UTC)
        turn = ConversationTurn(
            user_message=user_message,
            assistant_message=assistant_message,
            mode=mode,
            canonical_command=canonical_command or None,
            referent=referent,
            timestamp=now,
        )
        self._recent_turns.append(turn)
        if len(self._recent_turns) > MAX_RECENT_TURNS:
            self._recent_turns = self._recent_turns[-MAX_RECENT_TURNS:]

        self._last_user_utterance = user_message
        self._last_assistant_message = assistant_message
        self._last_intent_mode = mode
        self._last_referent = referent
        self._timestamp = now

        if normalized_command and plugin_executed:
            self._last_normalized_command = normalized_command
            self._last_plugin_executed = plugin_executed
            if application_referenced is not None:
                self._last_application_referenced = application_referenced

        self._logger.info(
            "Interaction recorded: session=%s mode=%s user=%s",
            self._session_id,
            mode,
            user_message,
        )

        return self.get_context()

    def set_active_task(self, task: Task | None) -> SessionContext:
        """Store the active or most recently updated task snapshot."""
        self._active_task = task
        self._active_task_id = task.id if task else None
        return self.get_context()

    def set_computer_context(self, computer: ComputerContext | None) -> SessionContext:
        """Replace the compact computer context snapshot."""
        self._computer = computer
        return self.get_context()

    def update_from_observation(
        self,
        observation: ObservationSnapshot,
        *,
        action: ComputerAction | None = None,
        result: ActionResult | None = None,
        verified: bool | None = None,
    ) -> SessionContext:
        """Derive compact computer context from an observation and optional action outcome."""
        self._computer = merge_computer_context(
            previous=self._computer,
            observation=observation,
            browser=self._active_browser,
            action=action,
            result=result,
            verified=verified,
        )
        return self.get_context()

    def set_active_goal(
        self,
        *,
        active_goal: str | None,
        goal_status: str | None = None,
        completed_steps: int = 0,
        total_steps: int = 0,
    ) -> SessionContext:
        """Store the current goal lifecycle state."""
        self._active_goal = GoalContext(
            active_goal=active_goal,
            goal_status=goal_status,
            completed_steps=completed_steps,
            total_steps=total_steps,
        )
        return self.get_context()

    def clear_active_goal(self) -> SessionContext:
        """Clear running goal state after success or when superseded."""
        self._active_goal = None
        return self.get_context()

    def set_browser_context(
        self,
        *,
        debug_port: int,
        profile_dir: str,
        current_url: str | None = None,
        last_search_query: str | None = None,
        last_action: str | None = None,
        verified: bool = False,
    ) -> SessionContext:
        self._active_browser = BrowserContext(
            debug_port=debug_port,
            profile_dir=profile_dir,
            current_url=current_url,
            last_search_query=last_search_query,
            last_action=last_action,
            verified=verified,
        )
        previous = self._computer or ComputerContext()
        updates: dict[str, str | None] = {}
        if current_url:
            updates["active_browser_url"] = current_url
        if last_search_query and not previous.active_browser_title:
            updates["active_browser_title"] = last_search_query
        if updates:
            self._computer = replace(previous, **updates)
        return self.get_context()

    def get_context(self) -> SessionContext:
        """Return an immutable snapshot of the current session context."""
        return SessionContext(
            session_id=self._session_id,
            last_normalized_command=self._last_normalized_command,
            last_plugin_executed=self._last_plugin_executed,
            last_application_referenced=self._last_application_referenced,
            timestamp=self._timestamp,
            recent_turns=tuple(self._recent_turns),
            last_user_utterance=self._last_user_utterance,
            last_assistant_message=self._last_assistant_message,
            last_intent_mode=self._last_intent_mode,
            last_referent=self._last_referent,
            active_task=self._active_task,
            active_task_id=self._active_task_id,
            active_browser=self._active_browser,
            computer=self._computer,
            active_goal=self._active_goal,
        )

    def clear(self) -> None:
        """Reset mutable session fields while preserving the session identifier."""
        self._last_normalized_command = None
        self._last_plugin_executed = None
        self._last_application_referenced = None
        self._timestamp = None
        self._recent_turns = []
        self._last_user_utterance = None
        self._last_assistant_message = None
        self._last_intent_mode = None
        self._last_referent = None
        self._active_task = None
        self._active_task_id = None
        self._active_browser = None
        self._computer = None
        self._active_goal = None
        self._logger.info("Context cleared for session=%s", self._session_id)
