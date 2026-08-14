"""Phase 3 tests for browser workflow planning, context, and execution."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.core.command_engine.command_engine import CommandEngine, CommandExecutionResult
from app.core.command_engine.decomposer import CommandDecomposer
from app.core.context.context_engine import ContextEngine
from app.core.intent.ai_resolver import AiIntentResolver
from app.core.intent.gemini_provider import GeminiIntentProvider
from app.core.intent.models import ResolvedIntent
from app.core.intent.prompt_builder import build_intent_resolution_prompt
from app.core.nlp.processor import RuleBasedLanguageProcessor
from app.core.task.executor import TaskExecutor
from app.core.task.models import TASK_FAILURE_SPEECH, TASK_SUCCESS_SPEECH
from app.core.task.planner import TaskPlanner
from app.domain.schemas.command import CommandRequest
from app.services.tts_service import TTSService
from helpers import build_command_service

BROWSER_COMMANDS = [
    "open chrome",
    "browser navigate",
    "browser search",
    "browser play result",
]


def _planner() -> TaskPlanner:
    return TaskPlanner(
        language_processor=RuleBasedLanguageProcessor(),
        command_decomposer=CommandDecomposer(),
    )


def _ghazal_workflow_intents() -> list[ResolvedIntent]:
    return [
        ResolvedIntent(canonical_command="open chrome", mode="execute", parameters={}),
        ResolvedIntent(
            canonical_command="browser navigate",
            mode="execute",
            parameters={"url": "https://www.youtube.com"},
        ),
        ResolvedIntent(
            canonical_command="browser search",
            mode="execute",
            parameters={"query": "ghazal"},
        ),
        ResolvedIntent(
            canonical_command="browser play result",
            mode="execute",
            parameters={"rank": 1},
        ),
    ]


def test_planner_builds_four_step_ghazal_workflow_from_mocked_gemini_intents() -> None:
    planner = _planner()
    context = ContextEngine(session_id="phase3-ghazal-plan").get_context()
    utterance = "Chrome kholo, YouTube kholo, ghazal search karo, pehli wali chalao"

    plan = planner.plan(
        utterance,
        _ghazal_workflow_intents(),
        context=context,
        known_commands=BROWSER_COMMANDS,
    )

    assert plan.error is None
    assert plan.task is not None
    assert len(plan.task.steps) == 4
    assert [step.canonical_command for step in plan.task.steps] == [
        "open chrome",
        "browser navigate",
        "browser search",
        "browser play result",
    ]
    assert plan.task.steps[0].parameters == {}
    assert plan.task.steps[1].parameters == {"url": "https://www.youtube.com"}
    assert plan.task.steps[2].parameters == {"query": "ghazal"}
    assert plan.task.steps[3].parameters == {"rank": 1}


def test_planner_rejects_parameter_leakage_on_decomposed_intent() -> None:
    language_processor = MagicMock()
    language_processor.process.side_effect = lambda text: text
    planner = TaskPlanner(
        language_processor=language_processor,
        command_decomposer=CommandDecomposer(),
    )
    context = ContextEngine(session_id="phase3-leak").get_context()
    intents = [
        ResolvedIntent(
            canonical_command="browser navigate browser search",
            mode="execute",
            parameters={"url": "https://www.youtube.com", "query": "ghazal"},
        )
    ]

    plan = planner.plan(
        "browser navigate browser search",
        intents,
        context=context,
        known_commands=BROWSER_COMMANDS,
    )

    assert plan.task is None
    assert plan.error is not None
    assert "cannot be safely decomposed" in plan.error


def test_planner_rejects_open_chrome_with_search_parameters() -> None:
    planner = _planner()
    context = ContextEngine(session_id="phase3-open-chrome-params").get_context()
    intents = [
        ResolvedIntent(
            canonical_command="open chrome",
            mode="execute",
            parameters={"query": "ghazal"},
        )
    ]

    plan = planner.plan(
        "open chrome",
        intents,
        context=context,
        known_commands=BROWSER_COMMANDS,
    )

    assert plan.task is None
    assert plan.error is not None
    assert "open chrome" in plan.error.lower()


def test_planner_rejects_unexpected_browser_search_parameters() -> None:
    planner = _planner()
    context = ContextEngine(session_id="phase3-search-params").get_context()
    intents = [
        ResolvedIntent(
            canonical_command="browser search",
            mode="execute",
            parameters={"url": "https://www.youtube.com", "query": "ghazal"},
        )
    ]

    plan = planner.plan(
        "browser search",
        intents,
        context=context,
        known_commands=BROWSER_COMMANDS,
    )

    assert plan.task is None
    assert plan.error is not None
    assert "unsupported parameters" in plan.error


def test_planner_skips_open_chrome_when_verified_browser_already_active() -> None:
    planner = _planner()
    engine = ContextEngine(session_id="phase3-skip-chrome")
    engine.set_browser_context(
        debug_port=9333,
        profile_dir="C:/Users/Test/AppData/Local/Racchha/ChromeProfile",
        current_url="https://www.youtube.com/",
        verified=True,
    )
    context = engine.get_context()

    plan = planner.plan(
        "YouTube kholo aur ghazal search karo",
        _ghazal_workflow_intents(),
        context=context,
        known_commands=BROWSER_COMMANDS,
    )

    assert plan.task is not None
    assert [step.canonical_command for step in plan.task.steps] == [
        "browser navigate",
        "browser search",
        "browser play result",
    ]


def test_active_browser_is_included_in_gemini_prompt() -> None:
    engine = ContextEngine(session_id="phase3-prompt-browser")
    engine.set_browser_context(
        debug_port=9333,
        profile_dir="C:/Users/Test/AppData/Local/Racchha/ChromeProfile",
        current_url="https://www.youtube.com/",
        last_search_query="ghazal",
        last_action="browser_search",
        verified=True,
    )
    context = engine.get_context()

    prompt = build_intent_resolution_prompt(
        utterance="Ab YouTube kholo",
        context=context,
        available_commands=BROWSER_COMMANDS,
    )

    assert '"active_browser"' in prompt
    assert '"verified": true' in prompt
    assert "9333" in prompt
    assert "ghazal" in prompt
    assert "Ab YouTube kholo" in prompt


def test_gemini_resolver_receives_active_browser_context() -> None:
    engine = ContextEngine(session_id="phase3-resolver-context")
    engine.set_browser_context(
        debug_port=9333,
        profile_dir="C:/Users/Test/AppData/Local/Racchha/ChromeProfile",
        current_url="https://www.youtube.com/",
        verified=True,
    )
    context = engine.get_context()
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    resolver = AiIntentResolver(provider=provider)

    with patch.object(
        provider,
        "_generate_json",
        return_value='{"intents":[{"canonical_command":"browser navigate","confidence":0.95,'
        '"parameters":{"url":"https://www.youtube.com"},"referent":null,'
        '"mode":"execute","clarification_message":null,"response_message":null}]}',
    ) as mock_generate:
        result = resolver.resolve(
            "Ab YouTube kholo",
            context=context,
            available_commands=BROWSER_COMMANDS,
        )

    prompt = mock_generate.call_args.kwargs["prompt"]
    assert '"active_browser"' in prompt
    assert '"verified": true' in prompt
    assert result[0].canonical_command == "browser navigate"
    assert result[0].parameters == {"url": "https://www.youtube.com"}


@pytest.mark.parametrize(
    ("utterance", "intents"),
    [
        (
            "Chrome kholo aur YouTube par ghazal search karo",
            [
                ResolvedIntent(canonical_command="open chrome", mode="execute"),
                ResolvedIntent(
                    canonical_command="browser navigate",
                    mode="execute",
                    parameters={"url": "https://www.youtube.com"},
                ),
                ResolvedIntent(
                    canonical_command="browser search",
                    mode="execute",
                    parameters={"query": "ghazal"},
                ),
            ],
        ),
        (
            "YouTube kholo aur Arijit Singh ka song search karo",
            [
                ResolvedIntent(
                    canonical_command="browser navigate",
                    mode="execute",
                    parameters={"url": "https://www.youtube.com"},
                ),
                ResolvedIntent(
                    canonical_command="browser search",
                    mode="execute",
                    parameters={"query": "Arijit Singh song"},
                ),
            ],
        ),
        (
            "Ab ghazal search karo",
            [
                ResolvedIntent(
                    canonical_command="browser search",
                    mode="execute",
                    parameters={"query": "ghazal"},
                ),
            ],
        ),
        (
            "Pehli wali chalao",
            [
                ResolvedIntent(
                    canonical_command="browser play result",
                    mode="execute",
                    parameters={"rank": 1},
                ),
            ],
        ),
    ],
)
def test_hinglish_gemini_output_is_planned_correctly(
    utterance: str,
    intents: list[ResolvedIntent],
) -> None:
    planner = _planner()
    context = ContextEngine(session_id="phase3-hinglish").get_context()

    plan = planner.plan(
        utterance,
        intents,
        context=context,
        known_commands=BROWSER_COMMANDS,
    )

    assert plan.error is None
    assert plan.task is not None
    assert [step.canonical_command for step in plan.task.steps] == [
        intent.canonical_command for intent in intents
    ]


def test_browser_workflow_stops_on_step_two_failure_with_fixed_tts() -> None:
    command_engine = MagicMock(spec=CommandEngine)
    command_engine.execute.side_effect = [
        CommandExecutionResult(
            plugin="ChromePlugin",
            status="success",
            message="Chrome is running.",
            verified=True,
            evidence={
                "action": "open_chrome",
                "process_exists": True,
                "window_exists": True,
            },
        ),
        CommandExecutionResult(
            plugin="ChromePlugin",
            status="error",
            message="Navigation failed.",
            verified=False,
            evidence={"action": "browser_navigate"},
        ),
    ]

    planner = _planner()
    context = ContextEngine(session_id="phase3-fail-step2").get_context()
    task = planner.plan(
        "Chrome kholo, YouTube kholo, ghazal search karo, pehli wali chalao",
        _ghazal_workflow_intents(),
        context=context,
        known_commands=BROWSER_COMMANDS,
    ).task
    assert task is not None

    executor = TaskExecutor(
        command_engine=command_engine,
        language_processor=RuleBasedLanguageProcessor(),
    )
    result = executor.execute(task)

    assert result.status == "error"
    assert result.spoken_message == TASK_FAILURE_SPEECH
    assert result.task.status == "failed"
    assert result.task.steps[0].status == "succeeded"
    assert result.task.steps[1].status == "failed"
    assert result.task.steps[2].status == "pending"
    assert result.task.steps[3].status == "pending"
    assert command_engine.execute.call_count == 2


def test_browser_workflow_success_uses_fixed_success_tts() -> None:
    command_engine = MagicMock(spec=CommandEngine)
    command_engine.execute.return_value = CommandExecutionResult(
        plugin="ChromePlugin",
        status="success",
        message="ok",
        verified=True,
        evidence={
            "action": "open_chrome",
            "process_exists": True,
            "window_exists": True,
        },
    )

    planner = _planner()
    context = ContextEngine(session_id="phase3-success-tts").get_context()
    task = planner.plan(
        "Chrome kholo",
        [ResolvedIntent(canonical_command="open chrome", mode="execute")],
        context=context,
        known_commands=BROWSER_COMMANDS,
    ).task
    assert task is not None

    executor = TaskExecutor(
        command_engine=command_engine,
        language_processor=RuleBasedLanguageProcessor(),
    )
    result = executor.execute(task)

    assert result.status == "success"
    assert result.spoken_message == TASK_SUCCESS_SPEECH


def test_full_four_step_workflow_through_command_service_with_mocked_gemini() -> None:
    mock_tts = MagicMock()

    class _GhazalWorkflowResolver:
        def resolve(self, utterance, *, context, available_commands):
            _ = utterance
            _ = context
            _ = available_commands
            return _ghazal_workflow_intents()

    browser_results = [
        MagicMock(
            plugin="ChromePlugin",
            status="success",
            message="Chrome is running.",
            verified=True,
            evidence={
                "action": "open_chrome",
                "process_exists": True,
                "window_exists": True,
            },
        ),
        MagicMock(
            plugin="ChromePlugin",
            status="success",
            message="Navigated.",
            verified=True,
            evidence={
                "action": "browser_navigate",
                "requested_url": "https://www.youtube.com",
                "current_url": "https://www.youtube.com/",
            },
        ),
        MagicMock(
            plugin="ChromePlugin",
            status="success",
            message="Searched.",
            verified=True,
            evidence={
                "action": "browser_search",
                "query": "ghazal",
                "current_url": "https://www.youtube.com/results?search_query=ghazal",
            },
        ),
        MagicMock(
            plugin="ChromePlugin",
            status="success",
            message="Playing.",
            verified=True,
            evidence={
                "action": "browser_play_result",
                "playback_verified": True,
            },
        ),
    ]

    with patch(
        "app.core.plugins.plugin_manager.PluginManager.execute",
        side_effect=browser_results,
    ):
        service = build_command_service(
            intent_resolver=_GhazalWorkflowResolver(),
            tts_service=TTSService(synthesizer=mock_tts),
            context_engine=ContextEngine(session_id="phase3-full-workflow"),
        )
        response = service.execute(
            CommandRequest(
                command="Chrome kholo, YouTube kholo, ghazal search karo, pehli wali chalao"
            )
        )

    assert response.status == "success"
    assert response.plugin == "Task"
    assert len(response.results or []) == 4
    mock_tts.speak.assert_called_once_with(TASK_SUCCESS_SPEECH)


def test_conversation_mode_still_uses_gemini_response_not_task_tts() -> None:
    mock_tts = MagicMock()
    conversational = "Main bilkul badhiya hoon Gurubhai!"

    class _ConversationResolver:
        def resolve(self, utterance, *, context, available_commands):
            _ = utterance
            _ = context
            _ = available_commands
            return [
                ResolvedIntent(
                    canonical_command="",
                    mode="conversation",
                    response_message=conversational,
                )
            ]

    service = build_command_service(
        intent_resolver=_ConversationResolver(),
        tts_service=TTSService(synthesizer=mock_tts),
    )
    response = service.execute(CommandRequest(command="Racchha Gurubhai kya haal hai?"))

    assert response.status == "success"
    assert response.plugin == "ConversationPlugin"
    assert response.message == conversational
    mock_tts.speak.assert_called_once_with(conversational)
    assert mock_tts.speak.call_args.args[0] != TASK_SUCCESS_SPEECH
