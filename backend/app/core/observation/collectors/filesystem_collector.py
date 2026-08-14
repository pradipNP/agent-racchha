"""Best-effort Explorer path detection via UI Automation."""

from __future__ import annotations

import re

from app.core.logger.logger import get_logger
from app.core.observation.models import FilesystemContext, UiElementNode, WindowInfo

_DRIVE_PATH = re.compile(r"^[A-Za-z]:\\")
_UNC_PATH = re.compile(r"^\\\\[^\\]+\\[^\\]+")
_EXPLORER_NAMES = {"explorer.exe", "explorer"}


class FilesystemCollector:
    """Detect current File Explorer path from foreground UIA when possible."""

    def __init__(self) -> None:
        self._logger = get_logger(__name__)

    def collect(
        self,
        *,
        foreground: WindowInfo | None,
        ui_elements_flat: tuple[UiElementNode, ...],
    ) -> FilesystemContext:
        if foreground is None or not self._is_explorer_foreground(foreground):
            return FilesystemContext(current_path=None, source="unknown")

        for element in ui_elements_flat:
            path = self._path_from_element(element)
            if path:
                return FilesystemContext(current_path=path, source="explorer_address_bar")

        self._logger.debug("Explorer foreground detected but path was not found.")
        return FilesystemContext(current_path=None, source="unknown")

    @staticmethod
    def _is_explorer_foreground(foreground: WindowInfo) -> bool:
        process = (foreground.process_name or "").lower()
        executable = (foreground.executable or "").lower()
        if process in _EXPLORER_NAMES or executable.endswith("\\explorer.exe"):
            return True
        title = foreground.title.lower()
        return "file explorer" in title or title.endswith(" - explorer")

    @staticmethod
    def _path_from_element(element: UiElementNode) -> str | None:
        candidates: list[str] = []

        if element.name.strip():
            candidates.append(element.name.strip())
        if element.automation_id.strip() in {"Address", "1001", "BreadcrumbBar"}:
            if element.name.strip():
                candidates.append(element.name.strip())

        control = element.control_type.lower()
        if "edit" in control or "combobox" in control:
            if element.name.strip():
                candidates.append(element.name.strip())

        for raw in candidates:
            normalized = FilesystemCollector._normalize_path_candidate(raw)
            if normalized:
                return normalized
        return None

    @staticmethod
    def _normalize_path_candidate(raw: str) -> str | None:
        text = raw.strip().strip('"').strip("'")
        if not text:
            return None

        if _DRIVE_PATH.match(text) or _UNC_PATH.match(text):
            return text.rstrip("\\") if len(text) > 3 else text

        lowered = text.lower()
        if lowered in {"home", "gallery", "this pc", "quick access"}:
            return None

        if re.match(r"^[A-Za-z]:$", text):
            return f"{text.upper()}\\"

        if "\\" in text and ":" in text.split("\\", 1)[0]:
            return text

        return None
