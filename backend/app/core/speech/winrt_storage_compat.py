"""Minimal WinRT Storage.Streams registration for OneCore playback."""

from __future__ import annotations

import sys
from enum import IntEnum
from types import ModuleType


def ensure_winrt_storage_streams() -> None:
    """
    Ensure pywinrt type checks for IRandomAccessStream succeed during playback.

    MediaPlayer.set_stream_source expects types from winrt.windows.storage.streams.
    When that package is not installed, register lightweight stubs backed by the
    SpeechSynthesisStream types already provided by winrt-Windows.Media.SpeechSynthesis.
    """
    module_name = "winrt.windows.storage.streams"
    existing = sys.modules.get(module_name)
    if existing is not None and hasattr(existing, "_IRandomAccessStream"):
        return

    try:
        import winrt.windows.storage.streams  # noqa: F401
        return
    except ModuleNotFoundError:
        pass

    from winrt.windows.media.speechsynthesis import SpeechSynthesisStream

    class InputStreamOptions(IntEnum):
        NONE = 0
        PARTIAL = 1
        READ_AHEAD = 2

    streams = ModuleType(module_name)
    streams.InputStreamOptions = InputStreamOptions
    streams._IRandomAccessStream = SpeechSynthesisStream
    streams._IRandomAccessStreamWithContentType = SpeechSynthesisStream
    streams._IInputStream = SpeechSynthesisStream
    streams._IOutputStream = SpeechSynthesisStream
    streams._IContentTypeProvider = SpeechSynthesisStream

    storage = ModuleType("winrt.windows.storage")
    storage.streams = streams
    sys.modules["winrt.windows.storage"] = storage
    sys.modules[module_name] = streams
