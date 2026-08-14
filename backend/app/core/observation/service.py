"""Capture runtime observations after computer actions."""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.context.models import BrowserContext
from app.core.logger.logger import get_logger
from app.core.observation.collectors.filesystem_collector import FilesystemCollector
from app.core.observation.collectors.uia_collector import UiaCollector
from app.core.observation.collectors.window_collector import WindowCollector
from app.core.observation.constants import (
    DEFAULT_OBSERVATION_TIMEOUT_SECONDS,
    MAX_UIA_DEPTH,
    MAX_UIA_NODES,
)
from app.core.observation.models import ObservationSnapshot, UiElementNode
from app.core.observation.summarizer import ObservationSummarizer


class ObservationService:
    """Capture read-only desktop observations for verification and planning."""

    def __init__(
        self,
        *,
        window_collector: WindowCollector | None = None,
        uia_collector: UiaCollector | None = None,
        filesystem_collector: FilesystemCollector | None = None,
        summarizer: ObservationSummarizer | None = None,
    ) -> None:
        self._logger = get_logger(__name__)
        self._windows = window_collector or WindowCollector()
        self._uia = uia_collector or UiaCollector()
        self._filesystem = filesystem_collector or FilesystemCollector()
        self._summarizer = summarizer or ObservationSummarizer()

    def capture(
        self,
        *,
        scope: str = "foreground",
        include_tree: bool = True,
        max_depth: int = MAX_UIA_DEPTH,
        max_nodes: int = MAX_UIA_NODES,
        timeout_seconds: float = DEFAULT_OBSERVATION_TIMEOUT_SECONDS,
        browser_context: BrowserContext | None = None,
    ) -> ObservationSnapshot:
        captured_at = datetime.now(UTC)
        foreground = None
        windows: tuple = ()
        ui_tree: UiElementNode | None = None
        ui_elements_flat: tuple[UiElementNode, ...] = ()
        failures: list[str] = []

        try:
            foreground, windows = self._windows.collect()
        except Exception as exc:
            failures.append(f"window_collector: {exc}")
            self._logger.debug("Window collection failed: %s", exc)

        if include_tree and scope in {"foreground", "desktop"}:
            try:
                ui_tree, ui_elements_flat = self._uia.collect(
                    max_depth=max_depth,
                    max_nodes=max_nodes,
                    timeout_seconds=timeout_seconds,
                )
            except Exception as exc:
                failures.append(f"uia_collector: {exc}")
                self._logger.debug("UIA collection failed: %s", exc)

        filesystem = None
        try:
            filesystem = self._filesystem.collect(
                foreground=foreground,
                ui_elements_flat=ui_elements_flat,
            )
        except Exception as exc:
            failures.append(f"filesystem_collector: {exc}")
            self._logger.debug("Filesystem collection failed: %s", exc)

        snapshot = ObservationSnapshot(
            captured_at=captured_at,
            foreground=foreground,
            windows=windows,
            ui_tree=ui_tree,
            ui_elements_flat=ui_elements_flat,
            filesystem=filesystem,
            browser=browser_context,
            summary="",
            collector_failures=tuple(failures),
        )
        try:
            summary = self._summarizer.summarize(snapshot)
        except Exception as exc:
            failures.append(f"summarizer: {exc}")
            self._logger.debug("Observation summarization failed: %s", exc)
            summary = ""
        return ObservationSnapshot(
            captured_at=captured_at,
            foreground=foreground,
            windows=windows,
            ui_tree=ui_tree,
            ui_elements_flat=ui_elements_flat,
            filesystem=filesystem,
            browser=browser_context,
            summary=summary,
            collector_failures=tuple(failures),
        )
