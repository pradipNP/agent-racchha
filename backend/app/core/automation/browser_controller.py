"""High-level browser actions used by ChromePlugin."""

from __future__ import annotations

from typing import Any

from app.core.automation.cdp_client import CdpConnectionError
from app.core.automation.chrome_session import ChromeSessionManager
from app.core.automation.polling import poll_until
from app.core.automation.url_security import UnsafeUrlError, normalize_http_url
from app.core.automation.window_utils import (
    chrome_window_exists_for_pids,
    list_chrome_pids_for_profile,
)
from app.core.automation.youtube import (
    FIRST_SEARCH_RESULT_SCRIPT,
    VIDEO_PLAYBACK_CHECK_SCRIPT,
    build_youtube_search_url,
    url_contains_search_query,
    url_contains_youtube,
)
from app.core.logger.logger import get_logger
from app.core.plugins.plugin_result import PluginResult


class BrowserController:
    """Execute verified browser actions through a Racchha-controlled Chrome session."""

    def __init__(self, session_manager: ChromeSessionManager | None = None) -> None:
        self._logger = get_logger(__name__)
        self._session = session_manager or ChromeSessionManager()

    @property
    def session_manager(self) -> ChromeSessionManager:
        return self._session

    def open_chrome(self) -> PluginResult:
        try:
            state = self._session.ensure_running()
        except (FileNotFoundError, CdpConnectionError, RuntimeError) as exc:
            return self._failure("open_chrome", str(exc))

        managed_pids = list_chrome_pids_for_profile(state.profile_dir)
        if not managed_pids and self._session._process is not None and self._session._process.poll() is None:
            managed_pids = {self._session._process.pid}

        evidence = {
            "action": "open_chrome",
            "debug_port": state.debug_port,
            "profile_dir": str(state.profile_dir),
            "process_exists": bool(managed_pids),
            "window_exists": chrome_window_exists_for_pids(managed_pids),
            "managed_pids": sorted(managed_pids),
        }
        if not evidence["process_exists"] or not evidence["window_exists"]:
            return self._failure("open_chrome", "Chrome process or window verification failed.", evidence)

        return PluginResult(
            status="success",
            message="Chrome is running.",
            verified=True,
            evidence=evidence,
        )

    def navigate(self, raw_url: str | None) -> PluginResult:
        if not raw_url:
            return self._failure("browser_navigate", "Missing required parameter 'url'.")

        try:
            url = normalize_http_url(raw_url)
            state = self._session.navigate(url)
        except (UnsafeUrlError, CdpConnectionError, FileNotFoundError, RuntimeError) as exc:
            return self._failure("browser_navigate", str(exc))

        client = self._session.connect_client()
        try:
            current_url = client.current_url()
            title = client.current_title()
        finally:
            client.close()

        evidence = {
            "action": "browser_navigate",
            "requested_url": url,
            "current_url": current_url,
            "title": title,
        }
        if not self._url_matches(current_url, url):
            return self._failure(
                "browser_navigate",
                f"Browser did not reach '{url}'.",
                evidence,
            )

        return PluginResult(
            status="success",
            message=f"Navigated to {url}.",
            verified=True,
            evidence=evidence,
        )

    def search(self, query: str | None) -> PluginResult:
        if not query or not query.strip():
            return self._failure("browser_search", "Missing required parameter 'query'.")

        search_url = build_youtube_search_url(query)
        navigate_result = self.navigate(search_url)
        if navigate_result.status != "success":
            return navigate_result

        client = self._session.connect_client()
        try:
            current_url = client.current_url()
            title = client.current_title()
        finally:
            client.close()

        evidence = {
            "action": "browser_search",
            "query": query.strip(),
            "requested_url": search_url,
            "current_url": current_url,
            "title": title,
        }
        if not url_contains_youtube(current_url) or not url_contains_search_query(current_url, query):
            return self._failure(
                "browser_search",
                f"YouTube search for '{query}' was not verified.",
                evidence,
            )

        self._session.update_search_query(query.strip(), current_url=current_url)
        return PluginResult(
            status="success",
            message=f"Searched YouTube for '{query.strip()}'.",
            verified=True,
            evidence=evidence,
        )

    def play_result(self, rank: int | None) -> PluginResult:
        if rank is None or rank < 1:
            return self._failure("browser_play_result", "Missing or invalid parameter 'rank'.")

        if rank != 1:
            return self._failure(
                "browser_play_result",
                "Only rank=1 is supported in the current browser automation phase.",
            )

        client = self._session.connect_client()
        try:
            video_url = client.evaluate(FIRST_SEARCH_RESULT_SCRIPT)
            if not video_url:
                return self._failure(
                    "browser_play_result",
                    "No YouTube search result could be identified.",
                )
            client.navigate(str(video_url))
            if not poll_until(
                lambda: bool(client.evaluate(VIDEO_PLAYBACK_CHECK_SCRIPT)),
                timeout_seconds=20.0,
            ):
                current_url = client.current_url()
                return self._failure(
                    "browser_play_result",
                    "Video playback did not start.",
                    {
                        "action": "browser_play_result",
                        "requested_rank": rank,
                        "video_url": str(video_url),
                        "current_url": current_url,
                    },
                )
            current_url = client.current_url()
            title = client.current_title()
        except CdpConnectionError as exc:
            return self._failure("browser_play_result", str(exc))
        finally:
            client.close()

        evidence = {
            "action": "browser_play_result",
            "requested_rank": rank,
            "current_url": current_url,
            "title": title,
            "playback_verified": True,
        }
        return PluginResult(
            status="success",
            message="Started playback of the first YouTube result.",
            verified=True,
            evidence=evidence,
        )

    @staticmethod
    def _url_matches(current_url: str, expected_url: str) -> bool:
        current = normalize_http_url(current_url)
        expected = normalize_http_url(expected_url)
        current_host_path = current.split("://", 1)[-1]
        expected_host_path = expected.split("://", 1)[-1]
        return expected_host_path.rstrip("/") in current_host_path

    def _failure(
        self,
        action: str,
        message: str,
        evidence: dict[str, Any] | None = None,
    ) -> PluginResult:
        payload = {"action": action, **(evidence or {})}
        self._logger.warning("Browser action failed (%s): %s", action, message)
        return PluginResult(
            status="error",
            message=message,
            verified=False,
            evidence=payload,
        )
