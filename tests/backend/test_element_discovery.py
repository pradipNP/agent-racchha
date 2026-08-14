"""Tests for semantic UI element discovery."""

from __future__ import annotations

import pytest

from app.core.computer_control.element_discovery import ElementDiscoveryService
from app.core.computer_control.models import UiSelector
from app.core.observation.models import ObservationSnapshot, UiElementNode


def _node(
    *,
    name: str,
    control_type: str = "ButtonControl",
    automation_id: str = "",
    class_name: str = "",
    enabled: bool = True,
    visible: bool = True,
    children: tuple[UiElementNode, ...] = (),
    depth: int = 0,
) -> UiElementNode:
    return UiElementNode(
        name=name,
        control_type=control_type,
        automation_id=automation_id,
        class_name=class_name,
        enabled=enabled,
        visible=visible,
        children=children,
        depth=depth,
    )


def _snapshot(root: UiElementNode) -> ObservationSnapshot:
    flat = root.iter_flat()
    return ObservationSnapshot(ui_tree=root, ui_elements_flat=flat)


def test_exact_name_match() -> None:
    root = _node(name="App", control_type="WindowControl", children=(
        _node(name="Save", control_type="ButtonControl", depth=1),
    ))
    service = ElementDiscoveryService()
    selector = UiSelector(name="Save", match_mode="exact")
    matches = service.find_elements(_snapshot(root), selector)
    assert len(matches) == 1
    assert matches[0].name == "Save"


def test_contains_match() -> None:
    root = _node(name="Explorer", control_type="WindowControl", children=(
        _node(name="Local Disk (D:)", control_type="TreeItemControl", depth=1),
    ))
    selector = UiSelector(name="D:", control_type="TreeItem", match_mode="contains")
    match = ElementDiscoveryService().find_best_element(_snapshot(root), selector)
    assert match is not None
    assert "D:" in match.name


def test_regex_match() -> None:
    root = _node(name="App", children=(
        _node(name="Resume v2.pdf", control_type="ListItemControl", depth=1),
    ))
    selector = UiSelector(name=r"Resume.*\.pdf", control_type="ListItem", match_mode="regex")
    match = ElementDiscoveryService().find_best_element(_snapshot(root), selector)
    assert match is not None
    assert match.name == "Resume v2.pdf"


def test_control_type_filtering() -> None:
    root = _node(name="App", children=(
        _node(name="Save", control_type="TextControl", depth=1),
        _node(name="Save", control_type="ButtonControl", depth=1),
    ))
    selector = UiSelector(name="Save", control_type="Button", match_mode="exact")
    match = ElementDiscoveryService().find_best_element(_snapshot(root), selector)
    assert match is not None
    assert match.control_type == "ButtonControl"


def test_automation_id_filtering() -> None:
    root = _node(name="App", children=(
        _node(name="Address bar", control_type="EditControl", automation_id="Address", depth=1),
    ))
    selector = UiSelector(automation_id="Address")
    match = ElementDiscoveryService().find_best_element(_snapshot(root), selector)
    assert match is not None
    assert match.automation_id == "Address"


def test_ancestor_filtering() -> None:
    folder = _node(name="My Resume", control_type="TreeItemControl", depth=2)
    drives = _node(
        name="This PC",
        control_type="TreeItemControl",
        depth=1,
        children=(folder,),
    )
    root = _node(name="Explorer", control_type="WindowControl", children=(drives,))
    selector = UiSelector(name="My Resume", control_type="TreeItem", ancestor_name="This PC")
    match = ElementDiscoveryService().find_best_element(_snapshot(root), selector)
    assert match is not None
    assert match.name == "My Resume"


def test_enabled_filtering() -> None:
    root = _node(name="App", children=(
        _node(name="Save", enabled=False, depth=1),
    ))
    selector = UiSelector(name="Save", match_mode="exact", must_be_enabled=True)
    assert ElementDiscoveryService().find_best_element(_snapshot(root), selector) is None


def test_visible_filtering() -> None:
    root = _node(name="App", children=(
        _node(name="Save", visible=False, depth=1),
    ))
    selector = UiSelector(name="Save", match_mode="exact", must_be_visible=True)
    assert ElementDiscoveryService().find_best_element(_snapshot(root), selector) is None


def test_duplicate_element_handling_prefers_best_rank() -> None:
    root = _node(name="App", children=(
        _node(name="Save", control_type="TextControl", depth=1),
        _node(name="Save", control_type="ButtonControl", depth=1),
    ))
    selector = UiSelector(name="Save", control_type="Button", match_mode="exact")
    matches = ElementDiscoveryService().find_elements(_snapshot(root), selector)
    assert matches[0].control_type == "ButtonControl"


def test_best_match_ranking_exact_name_and_type() -> None:
    root = _node(name="App", children=(
        _node(name="Save", control_type="TextControl", depth=1),
        _node(name="Save", control_type="ButtonControl", depth=1),
    ))
    selector = UiSelector(name="Save", control_type="Button", match_mode="exact")
    best = ElementDiscoveryService().find_best_element(_snapshot(root), selector)
    assert best is not None
    assert best.control_type == "ButtonControl"


def test_no_match_behavior() -> None:
    root = _node(name="App", children=(_node(name="Cancel", depth=1),))
    selector = UiSelector(name="Save", match_mode="exact")
    assert ElementDiscoveryService().find_elements(_snapshot(root), selector) == []


def test_malformed_selector_rejection() -> None:
    root = _node(name="App")
    selector = UiSelector(match_mode="regex", name="[")
    assert ElementDiscoveryService().find_elements(_snapshot(root), selector) == []


def test_refine_selector_uses_discovered_metadata() -> None:
    node = _node(name="Save", control_type="ButtonControl", automation_id="saveBtn")
    selector = UiSelector(name="Save", control_type="Button", match_mode="contains")
    refined = ElementDiscoveryService.refine_selector(selector, node)
    assert refined.match_mode == "exact"
    assert refined.automation_id == "saveBtn"
