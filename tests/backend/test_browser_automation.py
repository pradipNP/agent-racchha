"""Tests for browser automation helpers and ChromePlugin wiring."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.core.automation.browser_controller import BrowserController
from app.core.automation.chrome_discovery import discover_chrome_executable
from app.core.automation.chrome_session import ChromeSessionManager, ChromeSessionState
from app.core.automation.url_security import UnsafeUrlError, normalize_http_url
from app.core.automation.youtube import build_youtube_search_url, url_contains_search_query
from app.core.command_engine.command import Command
from app.core.command_engine.command_engine import CommandEngine
from app.core.context.context_engine import ContextEngine
from app.core.intent.models import ResolvedIntent
from app.core.plugins.chrome_plugin import ChromePlugin
from app.core.plugins.plugin_result import PluginResult
from app.core.task.executor import TaskExecutor
from app.core.task.models import TASK_FAILURE_SPEECH, TASK_SUCCESS_SPEECH, TaskStep, VerificationSpec
from app.core.task.planner import TaskPlanner
from app.core.task.verifier import PluginResultVerifier
from app.dependencies import get_command_registry, get_language_processor
from app.domain.schemas.command import CommandRequest
from app.services.tts_service import TTSService
from helpers import build_command_service


def test_discover_chrome_executable_checks_common_windows_paths(tmp_path, monkeypatch) -> None:
    chrome_dir = tmp_path / "Google" / "Chrome" / "Application"
    chrome_dir.mkdir(parents=True)
    chrome_exe = chrome_dir / "chrome.exe"
    chrome_exe.write_text("stub", encoding="utf-8")

    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)

    assert discover_chrome_executable() == chrome_exe


def test_chrome_session_builds_launch_command_with_racchha_profile(tmp_path, monkeypatch) -> None:
    chrome_dir = tmp_path / "Google" / "Chrome" / "Application"
    chrome_dir.mkdir(parents=True)
    chrome_exe = chrome_dir / "chrome.exe"
    chrome_exe.write_text("stub", encoding="utf-8")
    profile_dir = tmp_path / "Racchha" / "ChromeProfile"

    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)

    manager = ChromeSessionManager(debug_port=9333, profile_dir=profile_dir)
    launched: list[list[str]] = []

    def _fake_popen(command, **_kwargs):
        launched.append(list(command))
        return MagicMock()

    with (
        patch.object(manager, "_debug_port_is_ready", return_value=False),
        patch("app.core.automation.chrome_session.subprocess.Popen", side_effect=_fake_popen),
        patch.object(manager, "_verify_launch_state", return_value=True),
        patch(
            "app.core.automation.chrome_session.poll_until",
            return_value=True,
        ),
    ):
        state = manager.ensure_running()

    assert launched
    command = launched[0]
    assert command[0] == str(chrome_exe)
    assert "--remote-debugging-port=9333" in command
    assert f"--user-data-dir={profile_dir}" in command
    assert "--remote-allow-origins=*" in command
    assert "--remote-debugging-address=127.0.0.1" in command    
    assert state.profile_dir == profile_dir


def test_chrome_session_reuses_existing_debug_port() -> None:
    manager = ChromeSessionManager(debug_port=9333)
    with (
        patch.object(manager, "_debug_port_is_ready", return_value=True),
        patch.object(manager, "_verify_cdp_websocket", return_value=True),
        patch.object(manager, "_verify_launch_state", return_value=True),
        patch("app.core.automation.chrome_session.subprocess.Popen") as mock_popen,
    ):
        state = manager.ensure_running()

    mock_popen.assert_not_called()
    assert state.debug_port == 9333


def test_chrome_session_relaunches_when_cdp_websocket_is_incompatible(tmp_path, monkeypatch) -> None:
    chrome_dir = tmp_path / "Google" / "Chrome" / "Application"
    chrome_dir.mkdir(parents=True)
    chrome_exe = chrome_dir / "chrome.exe"
    chrome_exe.write_text("stub", encoding="utf-8")
    profile_dir = tmp_path / "Racchha" / "ChromeProfile"

    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)

    manager = ChromeSessionManager(debug_port=9333, profile_dir=profile_dir)
    launched: list[list[str]] = []

    def _fake_popen(command, **_kwargs):
        launched.append(list(command))
        return MagicMock()

    with (
        patch.object(manager, "_debug_port_is_ready", return_value=True),
        patch.object(manager, "_verify_cdp_websocket", return_value=False),
        patch.object(manager, "_terminate_stale_session") as mock_terminate,
        patch("app.core.automation.chrome_session.subprocess.Popen", side_effect=_fake_popen),
        patch.object(manager, "_verify_launch_state", return_value=True),
        patch("app.core.automation.chrome_session.poll_until", return_value=True),
    ):
        state = manager.ensure_running()

    mock_terminate.assert_called_once()
    assert launched
    assert "--remote-allow-origins=*" in launched[0]
    assert state.profile_dir == profile_dir


def test_normalize_http_url_rejects_unsafe_schemes() -> None:
    with pytest.raises(UnsafeUrlError):
        normalize_http_url("file:///C:/secret")

    assert normalize_http_url("youtube.com") == "https://youtube.com"


def test_build_youtube_search_url_encodes_spaces() -> None:
    url = build_youtube_search_url("Arijit Singh ghazal")
    assert "search_query=Arijit+Singh+ghazal" in url
    assert url_contains_search_query(url, "Arijit Singh ghazal")


def test_browser_commands_are_registered() -> None:
    commands = set(get_command_registry().list_known_commands())
    assert {
        "open chrome",
        "browser navigate",
        "browser search",
        "browser play result",
    }.issubset(commands)


def test_chrome_plugin_open_chrome_uses_controller() -> None:
    controller = MagicMock()
    controller.open_chrome.return_value = PluginResult(
        status="success",
        message="Chrome is running.",
        verified=True,
        evidence={"action": "open_chrome", "process_exists": True, "window_exists": True},
    )
    plugin = ChromePlugin(browser_controller=controller)
    plugin.initialize()

    result = plugin.execute(Command(raw="open chrome", action="open", target="chrome"))

    assert result.status == "success"
    controller.open_chrome.assert_called_once()


def test_chrome_plugin_passes_navigation_parameters() -> None:
    controller = MagicMock()
    controller.navigate.return_value = PluginResult(
        status="success",
        message="ok",
        verified=True,
        evidence={
            "action": "browser_navigate",
            "requested_url": "https://www.youtube.com",
            "current_url": "https://www.youtube.com/",
        },
    )
    plugin = ChromePlugin(browser_controller=controller)
    plugin.initialize()

    plugin.execute(
        Command(raw="browser navigate", action="browser", target="navigate"),
        parameters={"url": "https://www.youtube.com"},
    )

    controller.navigate.assert_called_once_with("https://www.youtube.com")


def test_browser_controller_navigate_verifies_url_with_mock_session() -> None:
    session = MagicMock()
    session.ensure_running.return_value = ChromeSessionState(
        debug_host="127.0.0.1",
        debug_port=9333,
        profile_dir=Path("C:/Racchha/ChromeProfile"),
    )
    client = MagicMock()
    session.connect_client.return_value = client
    client.current_url.return_value = "https://www.youtube.com/"
    client.current_title.return_value = "YouTube"
    session.navigate.return_value = session.ensure_running.return_value

    controller = BrowserController(session_manager=session)
    result = controller.navigate("https://www.youtube.com")

    assert result.status == "success"
    assert result.verified is True
    session.navigate.assert_called_once_with("https://www.youtube.com")


def test_browser_controller_search_verifies_query_in_url() -> None:
    session = MagicMock()
    session.ensure_running.return_value = ChromeSessionState(
        debug_host="127.0.0.1",
        debug_port=9333,
        profile_dir=Path("C:/Racchha/ChromeProfile"),
    )
    client = MagicMock()
    session.connect_client.return_value = client
    search_url = build_youtube_search_url("ghazal")
    client.current_url.return_value = search_url
    client.current_title.return_value = "ghazal - YouTube"
    session.navigate.return_value = session.ensure_running.return_value

    controller = BrowserController(session_manager=session)
    result = controller.search("ghazal")

    assert result.status == "success"
    assert result.evidence["query"] == "ghazal"


def test_task_planner_builds_browser_play_result_step() -> None:
    planner = TaskPlanner(
        language_processor=get_language_processor(),
        command_decomposer=__import__(
            "app.core.command_engine.decomposer", fromlist=["CommandDecomposer"]
        ).CommandDecomposer(),
    )
    context = ContextEngine(session_id="browser-plan").get_context()
    known = get_command_registry().list_known_commands()
    plan = planner.plan(
        "browser play result",
        [
            ResolvedIntent(
                canonical_command="browser play result",
                mode="execute",
                parameters={"rank": 1},
            )
        ],
        context=context,
        known_commands=known,
    )

    assert plan.task is not None
    step = plan.task.steps[0]
    assert step.canonical_command == "browser play result"
    assert step.parameters == {"rank": 1}
    assert step.verification.kind == "browser_play_result"


def test_verifier_requires_browser_evidence() -> None:
    verifier = PluginResultVerifier()
    step = TaskStep(
        id="1",
        kind="execute",
        canonical_command="open chrome",
        parameters={},
        referent=None,
        depends_on=(),
        status="pending",
        verification=VerificationSpec(kind="open_chrome"),
    )

    assert verifier.verify(
        step,
        plugin="ChromePlugin",
        status="success",
        message="ok",
        verified=True,
        evidence={"process_exists": True, "window_exists": True},
    )
    assert not verifier.verify(
        step,
        plugin="ChromePlugin",
        status="success",
        message="ok",
        verified=True,
        evidence={"process_exists": True, "window_exists": False},
    )


def test_verifier_rejects_navigation_without_matching_url() -> None:
    verifier = PluginResultVerifier()
    step = TaskStep(
        id="1",
        kind="execute",
        canonical_command="browser navigate",
        parameters={"url": "https://www.youtube.com"},
        referent=None,
        depends_on=(),
        status="pending",
        verification=VerificationSpec(kind="browser_navigate"),
    )

    assert not verifier.verify(
        step,
        plugin="ChromePlugin",
        status="success",
        message="ok",
        verified=True,
        evidence={
            "requested_url": "https://www.youtube.com",
            "current_url": "https://example.com/",
        },
    )


def test_task_executor_passes_parameters_to_command_engine() -> None:
    engine = MagicMock(spec=CommandEngine)
    engine.execute.return_value = MagicMock(
        plugin="ChromePlugin",
        status="success",
        message="Navigated",
        verified=True,
        evidence={
            "action": "browser_navigate",
            "requested_url": "https://www.youtube.com",
            "current_url": "https://www.youtube.com/",
        },
    )
    planner = TaskPlanner(
        language_processor=get_language_processor(),
        command_decomposer=__import__(
            "app.core.command_engine.decomposer", fromlist=["CommandDecomposer"]
        ).CommandDecomposer(),
    )
    context = ContextEngine(session_id="browser-params").get_context()
    task = planner.plan(
        "browser navigate",
        [
            ResolvedIntent(
                canonical_command="browser navigate",
                mode="execute",
                parameters={"url": "https://www.youtube.com"},
            )
        ],
        context=context,
        known_commands=get_command_registry().list_known_commands(),
    ).task
    assert task is not None

    executor = TaskExecutor(
        command_engine=engine,
        language_processor=get_language_processor(),
    )
    executor.execute(task)

    engine.execute.assert_called_once_with(
        "browser navigate",
        parameters={"url": "https://www.youtube.com"},
    )


def test_browser_failure_stops_task_and_uses_failure_tts() -> None:
    mock_tts = MagicMock()

    class _OpenChromeResolver:
        def resolve(self, utterance, *, context, available_commands):
            _ = utterance
            _ = context
            _ = available_commands
            return [ResolvedIntent(canonical_command="open chrome", mode="execute")]

    with patch(
        "app.core.plugins.plugin_manager.PluginManager.execute",
        return_value=PluginResult(
            status="error",
            message="Chrome failed",
            verified=False,
            evidence={"action": "open_chrome"},
        ),
    ):
        service = build_command_service(
            intent_resolver=_OpenChromeResolver(),
            tts_service=TTSService(synthesizer=mock_tts),
        )
        response = service.execute(CommandRequest(command="open chrome"))

    assert response.status == "error"
    mock_tts.speak.assert_called_once_with(TASK_FAILURE_SPEECH)


def test_browser_success_uses_fixed_success_tts() -> None:
    mock_tts = MagicMock()

    class _OpenChromeResolver:
        def resolve(self, utterance, *, context, available_commands):
            _ = utterance
            _ = context
            _ = available_commands
            return [ResolvedIntent(canonical_command="open chrome", mode="execute")]

    with patch(
        "app.core.plugins.plugin_manager.PluginManager.execute",
        return_value=PluginResult(
            status="success",
            message="Chrome is running.",
            verified=True,
            evidence={
                "action": "open_chrome",
                "process_exists": True,
                "window_exists": True,
            },
        ),
    ):
        service = build_command_service(
            intent_resolver=_OpenChromeResolver(),
            tts_service=TTSService(synthesizer=mock_tts),
        )
        service.execute(CommandRequest(command="open chrome"))

    mock_tts.speak.assert_called_once_with(TASK_SUCCESS_SPEECH)
