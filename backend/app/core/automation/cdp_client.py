"""Minimal Chrome DevTools Protocol client over WebSocket."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

import websocket


class CdpConnectionError(RuntimeError):
    """Raised when CDP connection or command execution fails."""


class CdpClient:
    """Small synchronous CDP client for Racchha browser automation."""

    def __init__(self, web_socket_debugger_url: str) -> None:
        self._web_socket_debugger_url = web_socket_debugger_url
        self._socket: websocket.WebSocket | None = None
        self._next_id = 0
        self._session_id: str | None = None

    @classmethod
    def from_http_debugger(cls, host: str, port: int) -> CdpClient:
        version_url = f"http://{host}:{port}/json/version"
        try:
            with urlopen(version_url, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except URLError as exc:
            raise CdpConnectionError("Chrome debug port is not reachable.") from exc

        ws_url = payload.get("webSocketDebuggerUrl")
        if not ws_url:
            raise CdpConnectionError("Chrome did not expose webSocketDebuggerUrl.")
        return cls(ws_url)

    @classmethod
    def from_target(cls, host: str, port: int) -> CdpClient:
        targets = list_debug_targets(host, port)
        page_targets = [target for target in targets if target.get("type") == "page"]
        if not page_targets:
            raise CdpConnectionError("No Chrome page targets are available.")
        ws_url = page_targets[0].get("webSocketDebuggerUrl")
        if not ws_url:
            raise CdpConnectionError("Chrome page target is missing webSocketDebuggerUrl.")
        return cls(ws_url)

    def connect(self) -> None:
        if self._socket is not None:
            return
        try:
            self._socket = websocket.create_connection(self._web_socket_debugger_url, timeout=10)
        except Exception as exc:
            raise CdpConnectionError(str(exc)) from exc
        self.call("Page.enable")
        self.call("Runtime.enable")

    def close(self) -> None:
        if self._socket is not None:
            self._socket.close()
            self._socket = None
            self._session_id = None

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if self._socket is None:
            raise CdpConnectionError("CDP client is not connected.")

        self._next_id += 1
        message_id = self._next_id
        payload: dict[str, Any] = {
            "id": message_id,
            "method": method,
            "params": params or {},
        }
        if self._session_id:
            payload["sessionId"] = self._session_id

        self._socket.send(json.dumps(payload))
        while True:
            raw = self._socket.recv()
            if not raw:
                raise CdpConnectionError("CDP connection closed unexpectedly.")
            response = json.loads(raw)
            if response.get("id") != message_id:
                continue
            if "error" in response:
                raise CdpConnectionError(str(response["error"]))
            return response.get("result", {})

    def evaluate(self, expression: str) -> Any:
        result = self.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        value = result.get("result", {}).get("value")
        if result.get("exceptionDetails"):
            raise CdpConnectionError(str(result["exceptionDetails"]))
        return value

    def navigate(self, url: str) -> None:
        self.call("Page.navigate", {"url": url})

    def current_url(self) -> str:
        value = self.evaluate("window.location.href")
        return str(value or "")

    def current_title(self) -> str:
        value = self.evaluate("document.title")
        return str(value or "")


def list_debug_targets(host: str, port: int) -> list[dict[str, Any]]:
    list_url = f"http://{host}:{port}/json/list"
    try:
        with urlopen(list_url, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except URLError as exc:
        raise CdpConnectionError("Chrome debug target list is unavailable.") from exc
    if not isinstance(payload, list):
        raise CdpConnectionError("Unexpected Chrome target list response.")
    return payload


def create_page_target(host: str, port: int, url: str) -> dict[str, Any]:
    create_url = f"http://{host}:{port}/json/new?{url}"
    try:
        with urlopen(create_url, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except URLError as exc:
        raise CdpConnectionError("Failed to create a Chrome page target.") from exc
    if not isinstance(payload, dict):
        raise CdpConnectionError("Unexpected Chrome new-target response.")
    return payload
