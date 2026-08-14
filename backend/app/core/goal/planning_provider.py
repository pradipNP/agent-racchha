"""Planning provider protocol and Gemini-backed goal replanning."""

from __future__ import annotations

import json
from typing import Protocol

from app.core.computer_control.action_validator import ActionValidationError, parse_goal_actions
from app.core.config import settings
from app.core.context.models import SessionContext
from app.core.goal.models import ReplanRequest, ReplanResult
from app.core.goal.replan_prompt_builder import build_goal_replan_prompt
from app.core.intent.errors import GeminiConfigurationError, GeminiProviderError, GeminiResponseError
from app.core.logger.logger import get_logger


class PlanningProvider(Protocol):
    """Provide validated recovery actions after a failed goal step."""

    def replan(
        self,
        request: ReplanRequest,
        *,
        session_context: SessionContext | None = None,
    ) -> ReplanResult: ...


class GeminiGoalReplanProvider:
    """Gemini-backed bounded replan provider with strict action validation."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.gemini_api_key
        configured_model = model if model is not None else settings.gemini_model
        self._model = (configured_model or "").strip()
        self._timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.goal_replan_timeout_seconds
        )
        self._logger = get_logger(__name__)

    def replan(
        self,
        request: ReplanRequest,
        *,
        session_context: SessionContext | None = None,
    ) -> ReplanResult:
        api_key = (self._api_key or "").strip()
        if not api_key:
            return ReplanResult(error="GEMINI_API_KEY is not configured.")
        if not self._model:
            return ReplanResult(error="GEMINI_MODEL is not configured.")

        prompt = build_goal_replan_prompt(request, session_context=session_context)
        try:
            raw_response = self._generate_json(
                prompt=prompt,
                api_key=api_key,
                model=self._model,
                timeout_seconds=self._timeout_seconds,
            )
        except GeminiProviderError as exc:
            return ReplanResult(error=str(exc))
        except Exception as exc:
            self._logger.exception("Goal replan request failed.")
            return ReplanResult(error="Goal replan request failed.")

        return self._parse_and_validate(raw_response)

    def _generate_json(
        self,
        *,
        prompt: str,
        api_key: str,
        model: str,
        timeout_seconds: float,
    ) -> str:
        from google import genai
        from google.genai import types

        timeout_ms = int(timeout_seconds * 1000)
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )

        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                ),
            )
        except Exception as exc:
            raise GeminiProviderError("Gemini replan API request failed.") from exc

        raw_text = (response.text or "").strip()
        if not raw_text:
            raise GeminiResponseError("Gemini returned an empty replan response.")
        self._logger.info("Received structured goal replan response from Gemini.")
        return raw_text

    def _parse_and_validate(self, raw_response: str) -> ReplanResult:
        try:
            payload = json.loads(raw_response)
        except json.JSONDecodeError:
            return ReplanResult(error="Gemini returned invalid replan JSON.")

        if not isinstance(payload, dict):
            return ReplanResult(error="Gemini replan response must be a JSON object.")

        rationale = payload.get("rationale")
        if rationale is not None and not isinstance(rationale, str):
            return ReplanResult(error="Replan rationale must be a string or null.")

        goal_actions_raw = payload.get("goal_actions")
        if goal_actions_raw is None:
            return ReplanResult(error="Replan response must include goal_actions.")
        if not isinstance(goal_actions_raw, list):
            return ReplanResult(error="Replan goal_actions must be an array.")
        if not goal_actions_raw:
            return ReplanResult(
                actions=tuple(),
                rationale=str(rationale).strip() if rationale else None,
                error="Replan returned no recovery actions.",
            )

        if not all(isinstance(item, dict) for item in goal_actions_raw):
            return ReplanResult(error="Each replan goal action must be a JSON object.")

        try:
            actions = tuple(parse_goal_actions(goal_actions_raw))
        except ActionValidationError as exc:
            return ReplanResult(error=str(exc))

        return ReplanResult(
            actions=actions,
            rationale=str(rationale).strip() if rationale else None,
        )


class StaticReplanProvider:
    """Deterministic replan provider for tests and scripted recovery."""

    def __init__(self, responses: dict[int, ReplanResult] | None = None) -> None:
        self._responses = responses or {}
        self._calls: list[ReplanRequest] = []

    @property
    def calls(self) -> tuple[ReplanRequest, ...]:
        return tuple(self._calls)

    def replan(
        self,
        request: ReplanRequest,
        *,
        session_context: SessionContext | None = None,
    ) -> ReplanResult:
        _ = session_context
        self._calls.append(request)
        return self._responses.get(
            request.replan_attempt,
            ReplanResult(error="No static replan configured."),
        )
