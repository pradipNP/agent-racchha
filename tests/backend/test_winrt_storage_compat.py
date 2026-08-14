"""Tests for WinRT Storage.Streams compatibility shim."""

from __future__ import annotations

import sys

from app.core.speech.winrt_storage_compat import ensure_winrt_storage_streams


def test_ensure_winrt_storage_streams_registers_streams_module() -> None:
    ensure_winrt_storage_streams()

    streams = sys.modules.get("winrt.windows.storage.streams")
    assert streams is not None
    assert hasattr(streams, "InputStreamOptions")
    assert hasattr(streams, "_IRandomAccessStream")


def test_ensure_winrt_storage_streams_is_idempotent() -> None:
    ensure_winrt_storage_streams()
    first = sys.modules["winrt.windows.storage.streams"]
    ensure_winrt_storage_streams()
    assert sys.modules["winrt.windows.storage.streams"] is first
