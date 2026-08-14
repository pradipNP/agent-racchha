"""Step verification helpers for task execution."""

from __future__ import annotations

from app.core.automation.url_security import normalize_http_url
from app.core.automation.youtube import url_contains_search_query, url_contains_youtube
from app.core.task.models import TaskStep


class PluginResultVerifier:
    """Verify plugin outcomes using action-specific evidence."""

    def verify(
        self,
        step: TaskStep,
        *,
        plugin: str,
        status: str,
        message: str,
        verified: bool = True,
        evidence: dict | None = None,
    ) -> bool:
        _ = plugin
        _ = message
        payload = evidence or {}

        if status != "success" or not verified:
            return False

        command = step.canonical_command.strip().lower()
        if command == "open chrome":
            return bool(payload.get("process_exists")) and bool(payload.get("window_exists"))

        if command == "browser navigate":
            requested = payload.get("requested_url")
            current = payload.get("current_url")
            if not requested or not current:
                return False
            try:
                expected = normalize_http_url(str(requested))
                actual = normalize_http_url(str(current))
            except ValueError:
                return False
            return expected.split("://", 1)[-1].rstrip("/") in actual.split("://", 1)[-1]

        if command == "browser search":
            query = payload.get("query") or step.parameters.get("query")
            current = payload.get("current_url")
            if not query or not current:
                return False
            return url_contains_youtube(str(current)) and url_contains_search_query(
                str(current),
                str(query),
            )

        if command == "browser play result":
            return bool(payload.get("playback_verified"))

        return True
