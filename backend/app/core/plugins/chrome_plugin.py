"""Real Chrome and browser automation plugin."""

from __future__ import annotations

from typing import Final

from app.core.automation.browser_controller import BrowserController
from app.core.command_engine.command import Command
from app.core.context.context_engine import ContextEngine
from app.core.logger.logger import get_logger
from app.core.plugins.base_plugin import BasePlugin
from app.core.plugins.plugin_metadata import PluginMetadata
from app.core.plugins.plugin_result import PluginResult

_SUPPORTED_COMMANDS: Final[list[str]] = [
    "open chrome",
    "browser navigate",
    "browser search",
    "browser play result",
]


class ChromePlugin(BasePlugin):
    """Handles Chrome launch and browser automation commands."""

    def __init__(
        self,
        *,
        browser_controller: BrowserController | None = None,
        context_engine: ContextEngine | None = None,
    ) -> None:
        self._logger = get_logger(__name__)
        self._browser = browser_controller or BrowserController()
        self._context_engine = context_engine
        self._initialized = False

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="ChromePlugin",
            version="2.0.0",
            description="Handles Chrome launch and browser automation commands",
            supported_commands=list(_SUPPORTED_COMMANDS),
        )

    def initialize(self) -> None:
        self._logger.info("ChromePlugin initializing")
        self._initialized = True

    def execute(
        self,
        command: Command,
        *,
        parameters: dict | None = None,
    ) -> PluginResult:
        if not self._initialized:
            raise RuntimeError("ChromePlugin must be initialized before execution.")

        params = parameters or {}
        route = (command.action, command.target)
        if route == ("open", "chrome"):
            result = self._browser.open_chrome()
        elif route == ("browser", "navigate"):
            result = self._browser.navigate(params.get("url"))
        elif route == ("browser", "search"):
            result = self._browser.search(params.get("query"))
        elif route == ("browser", "play result"):
            rank = params.get("rank")
            parsed_rank = int(rank) if isinstance(rank, (int, str)) and str(rank).isdigit() else None
            result = self._browser.play_result(parsed_rank)
        else:
            return PluginResult(
                status="error",
                message=f"ChromePlugin does not handle '{command.raw}'.",
                verified=False,
            )

        self._update_browser_context(result)
        return result

    def shutdown(self) -> None:
        self._logger.info("ChromePlugin shutting down")
        self._initialized = False

    def _update_browser_context(self, result: PluginResult) -> None:
        try:
            from app.dependencies import get_context_engine

            context_engine = self._context_engine or get_context_engine()
        except Exception:
            return
        session_state = self._browser.session_manager.state
        if session_state is None:
            return
        context_engine.set_browser_context(
            debug_port=session_state.debug_port,
            profile_dir=str(session_state.profile_dir),
            current_url=session_state.current_url,
            last_search_query=session_state.last_search_query,
            last_action=str(result.evidence.get("action", "")),
            verified=result.verified and result.status == "success",
        )
