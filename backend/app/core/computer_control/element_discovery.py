"""Semantic UI element discovery from observation snapshots."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from app.core.computer_control.models import UiSelector
from app.core.observation.models import ObservationSnapshot, UiElementNode

MatchMode = Literal["exact", "contains", "regex"]

# Lower rank values indicate higher priority matches.
_RANK_EXACT_NAME_AND_TYPE = 1
_RANK_EXACT_AUTOMATION_ID = 2
_RANK_EXACT_NAME = 3
_RANK_CONTAINS_NAME = 4
_RANK_CLASS_OR_TYPE = 5
_RANK_REGEX = 6


@dataclass(frozen=True, slots=True)
class ScoredElement:
    """One UI element candidate with semantic match rank."""

    node: UiElementNode
    rank: int
    ancestors: tuple[str, ...]


class ElementDiscoveryService:
    """Find UI elements semantically within a captured observation snapshot."""

    def find_elements(
        self,
        snapshot: ObservationSnapshot,
        selector: UiSelector,
    ) -> list[UiElementNode]:
        scored = self._score_candidates(snapshot, selector)
        scored.sort(key=self._sort_key)
        return [item.node for item in scored]

    def find_best_element(
        self,
        snapshot: ObservationSnapshot,
        selector: UiSelector,
    ) -> UiElementNode | None:
        matches = self.find_elements(snapshot, selector)
        return matches[0] if matches else None

    def _score_candidates(
        self,
        snapshot: ObservationSnapshot,
        selector: UiSelector,
    ) -> list[ScoredElement]:
        if not self._selector_is_well_formed(selector):
            return []

        candidates: list[ScoredElement] = []
        for node, ancestors in self._iter_nodes_with_ancestors(snapshot):
            rank = self._rank_match(selector, node, ancestors)
            if rank is not None:
                candidates.append(ScoredElement(node=node, rank=rank, ancestors=ancestors))
        return candidates

    @staticmethod
    def _selector_is_well_formed(selector: UiSelector) -> bool:
        if selector.match_mode not in {"exact", "contains", "regex"}:
            return False
        if selector.match_mode == "regex" and selector.name:
            try:
                re.compile(selector.name)
            except re.error:
                return False
        return any(
            [
                selector.name,
                selector.automation_id,
                selector.control_type,
                selector.class_name,
            ]
        )

    @staticmethod
    def _iter_nodes_with_ancestors(
        snapshot: ObservationSnapshot,
    ) -> list[tuple[UiElementNode, tuple[str, ...]]]:
        if snapshot.ui_tree is not None:
            return ElementDiscoveryService._walk_tree(snapshot.ui_tree, ancestors=())

        results: list[tuple[UiElementNode, tuple[str, ...]]] = []
        for node in snapshot.ui_elements_flat:
            results.append((node, ()))
        return results

    @staticmethod
    def _walk_tree(
        node: UiElementNode,
        *,
        ancestors: tuple[str, ...],
    ) -> list[tuple[UiElementNode, tuple[str, ...]]]:
        current_ancestors = ancestors
        if node.name.strip():
            current_ancestors = (*ancestors, node.name.strip())
        results = [(node, ancestors)]
        for child in node.children:
            results.extend(ElementDiscoveryService._walk_tree(child, ancestors=current_ancestors))
        return results

    def _rank_match(
        self,
        selector: UiSelector,
        node: UiElementNode,
        ancestors: tuple[str, ...],
    ) -> int | None:
        if selector.must_be_enabled and not node.enabled:
            return None
        if selector.must_be_visible and not node.visible:
            return None
        if not self._ancestor_matches(selector, ancestors):
            return None
        if selector.class_name and selector.class_name.lower() not in node.class_name.lower():
            return None

        if selector.automation_id:
            if node.automation_id == selector.automation_id:
                if selector.control_type and self._control_type_matches(selector.control_type, node.control_type):
                    return _RANK_EXACT_NAME_AND_TYPE
                return _RANK_EXACT_AUTOMATION_ID
            return None

        if selector.name:
            name_rank = self._name_rank(selector, node)
            if name_rank is None:
                if selector.control_type and self._control_type_matches(selector.control_type, node.control_type):
                    return _RANK_CLASS_OR_TYPE
                return None
            if name_rank == _RANK_EXACT_NAME and selector.control_type:
                if self._control_type_matches(selector.control_type, node.control_type):
                    return _RANK_EXACT_NAME_AND_TYPE
            return name_rank

        if selector.control_type and self._control_type_matches(selector.control_type, node.control_type):
            return _RANK_CLASS_OR_TYPE

        return None

    @staticmethod
    def _ancestor_matches(selector: UiSelector, ancestors: tuple[str, ...]) -> bool:
        required = selector.ancestor_name or selector.parent_name
        if not required:
            return True
        needle = required.lower()
        return any(needle in ancestor.lower() for ancestor in ancestors)

    def _name_rank(self, selector: UiSelector, node: UiElementNode) -> int | None:
        expected = selector.name or ""
        actual = node.name
        mode = selector.match_mode

        if mode == "exact":
            if actual == expected:
                return _RANK_EXACT_NAME
            return None

        if mode == "contains":
            if expected.lower() in actual.lower():
                return _RANK_CONTAINS_NAME
            return None

        if mode == "regex":
            if re.search(expected, actual):
                return _RANK_REGEX
            return None

        return None

    @staticmethod
    def _control_type_matches(expected: str, actual: str) -> bool:
        expected_norm = expected.strip().lower().replace(" ", "").removesuffix("control")
        actual_norm = actual.strip().lower().replace(" ", "").removesuffix("control")
        return expected_norm == actual_norm or expected_norm in actual_norm or actual_norm in expected_norm

    @staticmethod
    def _sort_key(item: ScoredElement) -> tuple[int, int, int, str]:
        name_length = len(item.node.name)
        return (item.rank, item.node.depth, name_length, item.node.name.lower())

    @staticmethod
    def refine_selector(selector: UiSelector, node: UiElementNode) -> UiSelector:
        """Build a precise selector from a discovered observation node."""
        return UiSelector(
            name=node.name or selector.name,
            automation_id=node.automation_id or selector.automation_id,
            control_type=node.control_type or selector.control_type,
            class_name=node.class_name or selector.class_name,
            parent_name=selector.parent_name,
            ancestor_name=selector.ancestor_name,
            search_depth=selector.search_depth,
            must_be_enabled=selector.must_be_enabled,
            must_be_visible=selector.must_be_visible,
            match_mode="exact",
        )
