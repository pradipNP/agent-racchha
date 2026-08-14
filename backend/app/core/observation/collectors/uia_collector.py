"""Read-only UI Automation tree collection."""

from __future__ import annotations

import time
from typing import Any

from app.core.computer_control.uia_controller import UiaController
from app.core.logger.logger import get_logger
from app.core.observation.constants import (
    DEFAULT_OBSERVATION_TIMEOUT_SECONDS,
    MAX_UIA_DEPTH,
    MAX_UIA_NODES,
)
from app.core.observation.models import UiElementNode


class UiaCollector:
    """Collect a bounded UIA tree from the foreground window (read-only)."""

    def __init__(self, *, uia_controller: UiaController | None = None) -> None:
        self._logger = get_logger(__name__)
        self._uia = uia_controller or UiaController()

    def collect(
        self,
        *,
        max_depth: int = MAX_UIA_DEPTH,
        max_nodes: int = MAX_UIA_NODES,
        timeout_seconds: float = DEFAULT_OBSERVATION_TIMEOUT_SECONDS,
    ) -> tuple[UiElementNode | None, tuple[UiElementNode, ...]]:
        bounded_depth = max(1, min(max_depth, MAX_UIA_DEPTH))
        bounded_nodes = max(1, min(max_nodes, MAX_UIA_NODES))
        deadline = time.monotonic() + max(0.5, timeout_seconds)
        node_count = 0

        try:
            root_control = self._uia.get_foreground_control()
        except Exception as exc:
            self._logger.debug("Foreground UIA control unavailable: %s", exc)
            return None, ()

        if root_control is None:
            return None, ()

        try:
            tree, flat, node_count = self._walk_tree(
                root_control,
                depth=0,
                max_depth=bounded_depth,
                max_nodes=bounded_nodes,
                deadline=deadline,
            )
        except Exception as exc:
            self._logger.debug("UIA tree walk failed: %s", exc)
            return None, ()

        if tree is None:
            return None, ()

        if node_count >= bounded_nodes:
            self._logger.debug("UIA collection hit node cap (%s).", bounded_nodes)
        return tree, flat

    def _walk_tree(
        self,
        control: Any,
        *,
        depth: int,
        max_depth: int,
        max_nodes: int,
        deadline: float,
    ) -> tuple[UiElementNode | None, tuple[UiElementNode, ...], int]:
        if time.monotonic() >= deadline:
            return None, (), 0

        metadata = UiaController.read_element_metadata(control)
        if metadata is None:
            return None, (), 0

        node = UiElementNode(depth=depth, **metadata)
        flat: list[UiElementNode] = [node]
        count = 1

        if depth + 1 >= max_depth:
            return node, tuple(flat), count

        children: list[UiElementNode] = []
        try:
            child_controls = control.GetChildren()
        except Exception:
            child_controls = []

        for child in child_controls:
            if count >= max_nodes or time.monotonic() >= deadline:
                break
            child_node, child_flat, child_count = self._walk_tree(
                child,
                depth=depth + 1,
                max_depth=max_depth,
                max_nodes=max_nodes - count,
                deadline=deadline,
            )
            if child_node is None:
                continue
            children.append(child_node)
            flat.extend(child_flat)
            count += child_count

        if children:
            node = UiElementNode(
                name=node.name,
                control_type=node.control_type,
                automation_id=node.automation_id,
                class_name=node.class_name,
                enabled=node.enabled,
                visible=node.visible,
                bounding_rect=node.bounding_rect,
                children=tuple(children),
                depth=node.depth,
            )
            flat[0] = node

        return node, tuple(flat), count
