"""Racchha-controlled Chrome session with remote debugging."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from urllib.parse import urlparse

from app.core.automation.cdp_client import CdpClient, CdpConnectionError, create_page_target
from app.core.automation.chrome_discovery import discover_chrome_executable
from app.core.automation.polling import poll_until
from app.core.automation.url_security import normalize_http_url
from app.core.automation.window_utils import (
    chrome_window_exists_for_pids,
    list_chrome_pids_for_profile,
    terminate_chrome_for_profile,
)
from app.core.logger.logger import get_logger


@dataclass(frozen=True, slots=True)
class ChromeSessionState:
    """Runtime state for the Racchha-controlled Chrome instance."""

    debug_host: str
    debug_port: int
    profile_dir: Path
    current_url: str | None = None
    last_search_query: str | None = None


class ChromeSessionManager:
    """Launch or reuse a dedicated Racchha Chrome instance."""

    DEFAULT_HOST = "127.0.0.1"
    DEFAULT_PORT = 9333

    def __init__(
        self,
        *,
        debug_host: str = DEFAULT_HOST,
        debug_port: int = DEFAULT_PORT,
        profile_dir: Path | None = None,
    ) -> None:
        self._logger = get_logger(__name__)
        self._debug_host = debug_host
        self._debug_port = debug_port
        self._profile_dir = profile_dir or self._default_profile_dir()
        self._state: ChromeSessionState | None = None
        self._process: subprocess.Popen[str] | None = None

    @property
    def state(self) -> ChromeSessionState | None:
        return self._state

    def ensure_running(self) -> ChromeSessionState:
        if self._debug_port_is_ready() and self._verify_cdp_websocket():
            self._state = ChromeSessionState(
                debug_host=self._debug_host,
                debug_port=self._debug_port,
                profile_dir=self._profile_dir,
                current_url=self._state.current_url if self._state else None,
                last_search_query=self._state.last_search_query if self._state else None,
            )
            if not self._verify_launch_state():
                raise CdpConnectionError("Chrome debug port responded but verification failed.")
            return self._state

        if self._debug_port_is_ready():
            self._logger.warning(
                "Incompatible CDP session on port %s; terminating stale Racchha Chrome.",
                self._debug_port,
            )
            self._terminate_stale_session()

        executable = discover_chrome_executable()
        if executable is None:
            raise FileNotFoundError("Google Chrome is not installed on this system.")

        self._profile_dir.mkdir(parents=True, exist_ok=True)
        command = [
            str(executable),
            f"--remote-debugging-port={self._debug_port}",
            "--remote-allow-origins=*",
            "--remote-debugging-address=127.0.0.1",
            f"--user-data-dir={self._profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-popup-blocking",
            "about:blank",
        ]
        self._process = subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )

        if not poll_until(self._debug_port_is_ready, timeout_seconds=20.0):
            raise CdpConnectionError("Chrome did not expose its debug port in time.")

        if not poll_until(self._verify_launch_state, timeout_seconds=20.0):
            raise CdpConnectionError("Chrome launched but process/window verification failed.")

        self._state = ChromeSessionState(
            debug_host=self._debug_host,
            debug_port=self._debug_port,
            profile_dir=self._profile_dir,
        )
        return self._state

    def connect_client(self) -> CdpClient:
        state = self.ensure_running()
        try:
            client = CdpClient.from_target(state.debug_host, state.debug_port)
        except CdpConnectionError:
            create_page_target(state.debug_host, state.debug_port, "about:blank")
            client = CdpClient.from_target(state.debug_host, state.debug_port)
        client.connect()
        return client

    def navigate(self, raw_url: str) -> ChromeSessionState:
        url = normalize_http_url(raw_url)
        state = self.ensure_running()
        client = self.connect_client()
        try:
            client.navigate(url)
            expected_host = urlparse(url).netloc.lower()
            if not poll_until(
                lambda: urlparse(client.current_url()).netloc.lower() == expected_host,
                timeout_seconds=20.0,
            ):
                raise CdpConnectionError(f"Navigation to '{url}' was not verified.")
        finally:
            client.close()

        self._state = ChromeSessionState(
            debug_host=state.debug_host,
            debug_port=state.debug_port,
            profile_dir=state.profile_dir,
            current_url=url,
            last_search_query=state.last_search_query,
        )
        return self._state

    def update_search_query(self, query: str, *, current_url: str) -> ChromeSessionState:
        state = self.ensure_running()
        self._state = ChromeSessionState(
            debug_host=state.debug_host,
            debug_port=state.debug_port,
            profile_dir=state.profile_dir,
            current_url=current_url,
            last_search_query=query,
        )
        return self._state

    def _debug_port_is_ready(self) -> bool:
        try:
            CdpClient.from_http_debugger(self._debug_host, self._debug_port)
            return True
        except CdpConnectionError:
            return False

    def _verify_launch_state(self) -> bool:
        managed_pids = self._managed_chrome_pids()
        return bool(managed_pids) and chrome_window_exists_for_pids(managed_pids)

    def _managed_chrome_pids(self) -> set[int]:
        if self._process is not None and self._process.poll() is None:
            return {self._process.pid}
        return list_chrome_pids_for_profile(self._profile_dir)

    def _verify_cdp_websocket(self) -> bool:
        try:
            client = CdpClient.from_target(self._debug_host, self._debug_port)
            client.connect()
            client.close()
            return True
        except Exception:
            return False

    def _terminate_stale_session(self) -> None:
        terminate_chrome_for_profile(self._profile_dir)
        self._process = None
        self._state = None
        if poll_until(lambda: not self._debug_port_is_ready(), timeout_seconds=10.0):
            return
        self._logger.warning(
            "Debug port %s still responds after terminating Racchha Chrome.",
            self._debug_port,
        )

    @staticmethod
    def _default_profile_dir() -> Path:
        local_app_data = os.environ.get("LOCALAPPDATA")
        if not local_app_data:
            raise RuntimeError("LOCALAPPDATA is not available.")
        return Path(local_app_data) / "Racchha" / "ChromeProfile"
