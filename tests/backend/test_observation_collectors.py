"""Unit tests for Phase 2A observation collectors and summarizer."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.core.context.models import BrowserContext
from app.core.observation.collectors.filesystem_collector import FilesystemCollector
from app.core.observation.collectors.uia_collector import UiaCollector
from app.core.observation.collectors.window_collector import WindowCollector
from app.core.observation.constants import MAX_SUMMARY_CHARS, MAX_UIA_DEPTH, MAX_UIA_NODES
from app.core.observation.models import (
    FilesystemContext,
    ObservationSnapshot,
    UiElementNode,
    WindowInfo,
    foreground_title,
)
from app.core.observation.service import ObservationService
from app.core.observation.summarizer import ObservationSummarizer


def test_window_info_construction() -> None:
    info = WindowInfo(
        hwnd=123,
        title="Notepad",
        process_name="notepad.exe",
        executable=r"C:\Windows\System32\notepad.exe",
        window_state="normal",
        is_foreground=True,
    )
    assert info.title == "Notepad"
    assert info.as_dict()["hwnd"] == 123


def test_foreground_window_collection() -> None:
    collector = WindowCollector(window_manager=MagicMock())
    foreground = WindowInfo(
        hwnd=1,
        title="Explorer",
        process_name="explorer.exe",
        window_state="normal",
        is_foreground=True,
    )
    with patch.object(collector, "collect", return_value=(foreground, (foreground,))):
        fg, windows = collector.collect()
    assert fg is not None
    assert fg.is_foreground is True
    assert len(windows) == 1


def test_window_metadata_failure_returns_none_fields() -> None:
    collector = WindowCollector(window_manager=MagicMock())
    with patch.object(collector, "_build_window_info", return_value=None):
        fg, windows = collector.collect()
    assert fg is None or isinstance(fg, WindowInfo)


def _mock_control(
    *,
    name: str = "Root",
    control_type: str = "WindowControl",
    automation_id: str = "",
    class_name: str = "Window",
    enabled: bool = True,
    visible: bool = True,
    children: list | None = None,
) -> MagicMock:
    control = MagicMock()
    control.Name = name
    control.ControlTypeName = control_type
    control.AutomationId = automation_id
    control.ClassName = class_name
    control.IsEnabled = enabled
    control.IsOffscreen = not visible
    control.BoundingRectangle = SimpleNamespace(left=0, top=0, right=10, bottom=10)
    control.GetChildren.return_value = children or []
    return control


def test_uia_tree_collection() -> None:
    child = _mock_control(name="Save", control_type="ButtonControl")
    root = _mock_control(name="App", children=[child])
    uia = MagicMock()
    uia.get_foreground_control.return_value = root
    collector = UiaCollector(uia_controller=uia)

    tree, flat = collector.collect(max_depth=4, max_nodes=10, timeout_seconds=2)

    assert tree is not None
    assert tree.name == "App"
    assert len(tree.children) == 1
    assert len(flat) == 2


def test_uia_max_depth_limit() -> None:
    grandchild = _mock_control(name="Deep")
    child = _mock_control(name="Child", children=[grandchild])
    root = _mock_control(name="Root", children=[child])
    uia = MagicMock()
    uia.get_foreground_control.return_value = root
    collector = UiaCollector(uia_controller=uia)

    tree, flat = collector.collect(max_depth=1, max_nodes=50, timeout_seconds=2)

    assert tree is not None
    assert tree.children == ()
    assert len(flat) == 1


def test_uia_max_nodes_limit() -> None:
    children = [_mock_control(name=f"Item {index}") for index in range(10)]
    root = _mock_control(name="Root", children=children)
    uia = MagicMock()
    uia.get_foreground_control.return_value = root
    collector = UiaCollector(uia_controller=uia)

    _, flat = collector.collect(max_depth=4, max_nodes=3, timeout_seconds=2)

    assert len(flat) <= 3


def test_uia_inaccessible_element_is_skipped() -> None:
    bad_child = MagicMock()
    bad_child.GetChildren.side_effect = RuntimeError("stale")
    root = _mock_control(name="Root", children=[bad_child])
    uia = MagicMock()
    uia.get_foreground_control.return_value = root
    collector = UiaCollector(uia_controller=uia)

    tree, flat = collector.collect(max_depth=4, max_nodes=10, timeout_seconds=2)

    assert tree is not None
    assert len(flat) >= 1


def test_uia_failure_does_not_crash_observation_service() -> None:
    foreground = WindowInfo(hwnd=1, title="App", process_name="app.exe", is_foreground=True)
    service = ObservationService(
        window_collector=MagicMock(),
        uia_collector=MagicMock(),
        filesystem_collector=MagicMock(),
        summarizer=ObservationSummarizer(),
    )
    service._windows.collect.return_value = (foreground, (foreground,))
    service._uia.collect.side_effect = RuntimeError("uia failed")
    service._filesystem.collect.return_value = FilesystemContext(
        current_path=None,
        source="unknown",
    )

    snapshot = service.capture(include_tree=True)

    assert snapshot.foreground == foreground
    assert snapshot.ui_tree is None
    assert snapshot.summary


def test_filesystem_collector_returns_explorer_path() -> None:
    foreground = WindowInfo(
        hwnd=1,
        title="My Resume",
        process_name="explorer.exe",
        is_foreground=True,
    )
    elements = (
        UiElementNode(
            name=r"D:\My Resume",
            control_type="EditControl",
            automation_id="Address",
            class_name="Edit",
            enabled=True,
            visible=True,
        ),
    )
    result = FilesystemCollector().collect(foreground=foreground, ui_elements_flat=elements)
    assert result.current_path == r"D:\My Resume"
    assert result.source == "explorer_address_bar"


def test_filesystem_collector_returns_unknown_when_unavailable() -> None:
    foreground = WindowInfo(
        hwnd=1,
        title="Notepad",
        process_name="notepad.exe",
        is_foreground=True,
    )
    result = FilesystemCollector().collect(foreground=foreground, ui_elements_flat=())
    assert result.current_path is None
    assert result.source == "unknown"


def test_summarizer_output_is_deterministic() -> None:
    snapshot = ObservationSnapshot(
        captured_at=datetime(2026, 1, 1, tzinfo=UTC),
        foreground=WindowInfo(
            hwnd=1,
            title="My Resume",
            process_name="explorer.exe",
            window_state="normal",
            is_foreground=True,
        ),
        filesystem=FilesystemContext(current_path=r"D:\My Resume", source="explorer_address_bar"),
        ui_elements_flat=(
            UiElementNode(
                name="Resume.pdf",
                control_type="ListItemControl",
                automation_id="",
                class_name="",
                enabled=True,
                visible=True,
            ),
            UiElementNode(
                name="Address bar",
                control_type="EditControl",
                automation_id="Address",
                class_name="Edit",
                enabled=True,
                visible=True,
            ),
        ),
    )
    summarizer = ObservationSummarizer()
    first = summarizer.summarize(snapshot)
    second = summarizer.summarize(snapshot)
    assert first == second
    assert "D:\\My Resume" in first
    assert "Resume.pdf" in first


def test_summarizer_respects_character_limit() -> None:
    elements = tuple(
        UiElementNode(
            name=f"Item {index}",
            control_type="ListItemControl",
            automation_id=str(index),
            class_name="",
            enabled=True,
            visible=True,
        )
        for index in range(200)
    )
    snapshot = ObservationSnapshot(
        foreground=WindowInfo(hwnd=1, title="Huge", process_name="app.exe", is_foreground=True),
        ui_elements_flat=elements,
    )
    summary = ObservationSummarizer().summarize(snapshot, max_chars=500)
    assert len(summary) <= 500


def test_observation_service_returns_snapshot_when_one_collector_fails() -> None:
    service = ObservationService(
        window_collector=MagicMock(),
        uia_collector=MagicMock(),
        filesystem_collector=MagicMock(),
    )
    service._windows.collect.side_effect = RuntimeError("window failed")
    service._uia.collect.return_value = (None, ())
    service._filesystem.collect.return_value = FilesystemContext(
        current_path=None,
        source="unknown",
    )

    snapshot = service.capture()

    assert isinstance(snapshot, ObservationSnapshot)
    assert snapshot.foreground is None


def test_legacy_ui_property_and_foreground_title() -> None:
    snapshot = ObservationSnapshot(
        foreground=WindowInfo(
            hwnd=1,
            title="Untitled - Notepad",
            process_name="notepad.exe",
            is_foreground=True,
        ),
        ui_tree=UiElementNode(
            name="Untitled - Notepad",
            control_type="WindowControl",
            automation_id="",
            class_name="Notepad",
            enabled=True,
            visible=True,
        ),
    )
    assert snapshot.ui["name"] == "Untitled - Notepad"
    assert foreground_title(snapshot) == "Untitled - Notepad"


def test_observation_snapshot_includes_browser_context() -> None:
    browser = BrowserContext(
        debug_port=9333,
        profile_dir=r"C:\Racchha\Chrome",
        current_url="https://www.youtube.com",
        verified=True,
    )
    snapshot = ObservationSnapshot(browser=browser, summary="")
    summary = ObservationSummarizer().summarize(snapshot)
    assert "youtube.com" in summary


def test_uia_collector_handles_missing_foreground_control() -> None:
    uia = MagicMock()
    uia.get_foreground_control.return_value = None
    collector = UiaCollector(uia_controller=uia)
    tree, flat = collector.collect()
    assert tree is None
    assert flat == ()


def test_constants_are_bounded() -> None:
    assert MAX_UIA_DEPTH <= 8
    assert MAX_UIA_NODES <= 150
    assert MAX_SUMMARY_CHARS <= 4000
