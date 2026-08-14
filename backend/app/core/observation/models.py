"""Observation snapshots for goal verification and agent perception."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.core.context.models import BrowserContext


@dataclass(frozen=True, slots=True)
class WindowInfo:
    """Metadata for one top-level or foreground window."""

    hwnd: int | None
    title: str
    process_name: str | None = None
    executable: str | None = None
    window_state: str | None = None
    is_foreground: bool = False

    def as_dict(self) -> dict[str, Any]:
        """Legacy dict shape used by Phase 0/1 consumers."""
        return {
            "hwnd": self.hwnd,
            "title": self.title,
            "process_name": self.process_name,
            "executable": self.executable,
            "window_state": self.window_state,
            "is_foreground": self.is_foreground,
        }


@dataclass(frozen=True, slots=True)
class UiElementNode:
    """One node in a bounded UI Automation tree (read-only metadata)."""

    name: str
    control_type: str
    automation_id: str
    class_name: str
    enabled: bool
    visible: bool
    bounding_rect: dict[str, int] | None = None
    children: tuple[UiElementNode, ...] = field(default_factory=tuple)
    depth: int = 0

    def iter_flat(self) -> tuple[UiElementNode, ...]:
        """Pre-order flattening of this node and descendants."""
        nodes: list[UiElementNode] = [self]

        def _walk(node: UiElementNode) -> None:
            for child in node.children:
                nodes.append(child)
                _walk(child)

        _walk(self)
        return tuple(nodes)


@dataclass(frozen=True, slots=True)
class FilesystemContext:
    """Best-effort current Explorer path when detectable."""

    current_path: str | None
    source: str


@dataclass(frozen=True, slots=True)
class ObservationSnapshot:
    """Runtime desktop state captured read-only for verification and planning."""

    captured_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    foreground: WindowInfo | None = None
    windows: tuple[WindowInfo, ...] = field(default_factory=tuple)
    ui_tree: UiElementNode | None = None
    ui_elements_flat: tuple[UiElementNode, ...] = field(default_factory=tuple)
    filesystem: FilesystemContext | None = None
    browser: BrowserContext | None = None
    summary: str = ""
    collector_failures: tuple[str, ...] = field(default_factory=tuple)

    @property
    def ui(self) -> dict[str, Any]:
        """Legacy shallow UI metadata for Phase 0/1 consumers."""
        if self.ui_tree is None:
            return {}
        return {
            "scope": "foreground",
            "name": self.ui_tree.name,
            "control_type": self.ui_tree.control_type,
            "class_name": self.ui_tree.class_name,
            "automation_id": self.ui_tree.automation_id,
        }


def foreground_title(snapshot: ObservationSnapshot) -> str:
    """Return foreground window title from rich or legacy snapshot shapes."""
    foreground = snapshot.foreground
    if foreground is None:
        return ""
    if isinstance(foreground, WindowInfo):
        return foreground.title
    if isinstance(foreground, dict):
        return str(foreground.get("title", ""))
    return ""
