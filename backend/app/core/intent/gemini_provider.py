"""Gemini-backed structured intent resolution provider."""

from __future__ import annotations

import json
from typing import Any

from app.core.config import settings
from app.core.context.models import SessionContext
from app.core.intent.errors import (
    GeminiConfigurationError,
    GeminiProviderError,
    GeminiResponseError,
)
from app.core.intent.models import IntentMode, ResolvedIntent
from app.core.intent.prompt_builder import build_intent_resolution_prompt
from app.core.logger.logger import get_logger


class GeminiIntentProvider:
    """
    Sends intent-resolution requests to Gemini and validates structured output.

    This provider performs no command execution and touches no plugins or engines.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.gemini_api_key
        configured_model = model if model is not None else settings.gemini_model
        self._model = configured_model.strip()
        self._timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.gemini_request_timeout_seconds
        )
        self._logger = get_logger(__name__)

    def resolve_intents(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[ResolvedIntent]:
        api_key = (self._api_key or "").strip()
        if not api_key:
            raise GeminiConfigurationError("GEMINI_API_KEY is not configured.")

        if not self._model:
            raise GeminiConfigurationError("GEMINI_MODEL is not configured.")

        prompt = build_intent_resolution_prompt(
            utterance=utterance,
            context=context,
            available_commands=available_commands,
        )

        try:
            raw_response = self._generate_json(
                prompt=prompt,
                api_key=api_key,
                model=self._model,
                timeout_seconds=self._timeout_seconds,
            )
        except GeminiProviderError:
            raise
        except Exception as exc:
            raise GeminiProviderError(
                "Gemini intent resolution request failed."
            ) from exc

        return self._parse_and_validate(raw_response, available_commands)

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
            raise GeminiProviderError("Gemini API request failed.") from exc

        raw_text = (response.text or "").strip()
        if not raw_text:
            raise GeminiResponseError("Gemini returned an empty response.")

        self._logger.info("Received structured intent response from Gemini.")
        return raw_text

    def _parse_and_validate(
        self,
        raw_response: str,
        available_commands: list[str],
    ) -> list[ResolvedIntent]:
        try:
            payload = json.loads(raw_response)
        except json.JSONDecodeError as exc:
            raise GeminiResponseError("Gemini returned invalid JSON.") from exc

        if not isinstance(payload, dict):
            raise GeminiResponseError("Gemini response must be a JSON object.")

        intents_raw = payload.get("intents")
        if not isinstance(intents_raw, list) or not intents_raw:
            raise GeminiResponseError("Gemini response must include a non-empty intents array.")

        known_commands = {command.lower() for command in available_commands}
        return [
            self._parse_intent_item(item, known_commands)
            for item in intents_raw
        ]

    @staticmethod
    def _parse_intent_item(
        item: Any,
        known_commands: set[str],
    ) -> ResolvedIntent:
        if not isinstance(item, dict):
            raise GeminiResponseError("Each intent must be a JSON object.")

        mode = item.get("mode", "execute")
        if mode not in {"execute", "goal", "clarify", "conversation", "unsupported"}:
            raise GeminiResponseError(f"Unsupported intent mode: {mode}")

        raw_command = item.get("canonical_command")
        if raw_command is None:
            canonical_command = ""
        else:
            canonical_command = str(raw_command).strip()

        confidence = float(item.get("confidence", 0.0))
        parameters = item.get("parameters", {})
        referent = item.get("referent")
        clarification_message = item.get("clarification_message")
        response_message = item.get("response_message")
        user_goal = item.get("user_goal")
        goal_actions_raw = item.get("goal_actions", [])

        if not isinstance(parameters, dict):
            raise GeminiResponseError("Intent parameters must be an object.")

        if referent is not None and not isinstance(referent, str):
            raise GeminiResponseError("Intent referent must be a string or null.")

        if response_message is not None and not isinstance(response_message, str):
            raise GeminiResponseError(
                "Intent response_message must be a string or null."
            )

        if clarification_message is not None and not isinstance(
            clarification_message, str
        ):
            raise GeminiResponseError(
                "Intent clarification_message must be a string or null."
            )

        if user_goal is not None and not isinstance(user_goal, str):
            raise GeminiResponseError("Intent user_goal must be a string or null.")

        if not isinstance(goal_actions_raw, list):
            raise GeminiResponseError("Intent goal_actions must be an array.")

        goal_actions = tuple(
            action for action in goal_actions_raw if isinstance(action, dict)
        )
        if goal_actions_raw and len(goal_actions) != len(goal_actions_raw):
            raise GeminiResponseError("Each goal action must be a JSON object.")

        try:
            intent = ResolvedIntent(
                canonical_command=canonical_command,
                confidence=confidence,
                parameters=parameters,
                referent=referent,
                mode=mode,  # type: ignore[arg-type]
                clarification_message=clarification_message,
                response_message=response_message,
                user_goal=user_goal,
                goal_actions=goal_actions,
            )
        except ValueError as exc:
            raise GeminiResponseError("Invalid intent data from Gemini.") from exc

        GeminiIntentProvider._validate_intent_semantics(intent, known_commands)
        return intent
    @staticmethod
    def _validate_intent_semantics(
        intent: ResolvedIntent,
        known_commands: set[str],
    ) -> None:
        mode: IntentMode = intent.mode

        if mode == "execute":
            if intent.canonical_command.lower() not in known_commands:
                raise GeminiResponseError(
                    "Executable intent uses an unsupported canonical_command."
                )
            return

        if mode == "goal":
            from app.core.computer_control.action_validator import ActionValidationError, parse_goal_actions

            if not intent.goal_actions:
                raise GeminiResponseError("Goal intents must include goal_actions.")
            try:
                parse_goal_actions(list(intent.goal_actions))
            except ActionValidationError as exc:
                raise GeminiResponseError(str(exc)) from exc
            return

        if mode == "conversation":
            if not (intent.response_message or "").strip():
                raise GeminiResponseError(
                    "Conversation intents must include response_message."
                )
            return

        if mode == "clarify":
            if not (intent.clarification_message or "").strip():
                raise GeminiResponseError(
                    "Clarify intents must include clarification_message."
                )
            return

        if mode == "unsupported":
            if not (intent.response_message or "").strip():
                raise GeminiResponseError(
                    "Unsupported intents must include response_message."
                )
            return
