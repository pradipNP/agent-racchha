"""Convert observation snapshots into compact LLM-safe summaries."""

from __future__ import annotations

from app.core.observation.constants import MAX_SUMMARY_CHARS
from app.core.observation.models import ObservationSnapshot, UiElementNode, WindowInfo


class ObservationSummarizer:
    """Produce deterministic, bounded textual summaries of desktop state."""

    def summarize(self, snapshot: ObservationSnapshot, *, max_chars: int = MAX_SUMMARY_CHARS) -> str:
        bounded = max(256, min(max_chars, MAX_SUMMARY_CHARS))
        sections = [
            self._foreground_section(snapshot.foreground),
            self._filesystem_section(snapshot.filesystem),
            self._browser_section(snapshot.browser),
            self._windows_section(snapshot.windows),
            self._ui_section(snapshot.ui_elements_flat),
        ]
        text = "\n\n".join(section for section in sections if section).strip()
        if len(text) <= bounded:
            return text
        return text[: bounded - 3].rstrip() + "..."

    @staticmethod
    def _foreground_section(foreground: WindowInfo | None) -> str:
        if foreground is None:
            return "Foreground:\n- None"
        lines = [
            "Foreground:",
            f"- Application: {foreground.process_name or 'unknown'}",
            f"- Window: {foreground.title or 'untitled'}",
            f"- State: {foreground.window_state or 'unknown'}",
        ]
        if foreground.executable:
            lines.append(f"- Executable: {foreground.executable}")
        return "\n".join(lines)

    @staticmethod
    def _filesystem_section(filesystem) -> str:
        if filesystem is None:
            return ""
        if not filesystem.current_path:
            return "Explorer:\n- Current path: unknown"
        return f"Explorer:\n- Current path: {filesystem.current_path}"

    @staticmethod
    def _browser_section(browser) -> str:
        if browser is None:
            return ""
        lines = ["Browser:"]
        if browser.current_url:
            lines.append(f"- URL: {browser.current_url}")
        if browser.last_search_query:
            lines.append(f"- Last search: {browser.last_search_query}")
        if browser.last_action:
            lines.append(f"- Last action: {browser.last_action}")
        return "\n".join(lines) if len(lines) > 1 else ""

    @staticmethod
    def _windows_section(windows: tuple[WindowInfo, ...]) -> str:
        if not windows:
            return ""
        lines = ["Windows:"]
        for index, window in enumerate(windows[:10], start=1):
            marker = " (foreground)" if window.is_foreground else ""
            lines.append(
                f"- {index}. {window.process_name or 'unknown'} | {window.title}{marker}"
            )
        return "\n".join(lines)

    @staticmethod
    def _ui_section(elements: tuple[UiElementNode, ...]) -> str:
        if not elements:
            return "Visible UI:\n- None"

        seen: set[tuple[str, str, str]] = set()
        labels: list[str] = []
        for element in elements:
            label = ObservationSummarizer._element_label(element)
            if not label:
                continue
            key = (label.lower(), element.control_type.lower(), element.automation_id.lower())
            if key in seen:
                continue
            seen.add(key)
            labels.append(label)

        labels.sort(key=str.lower)
        lines = ["Visible UI:"]
        for index, label in enumerate(labels[:40], start=1):
            lines.append(f"- {index}. {label}")
        return "\n".join(lines)

    @staticmethod
    def _element_label(element: UiElementNode) -> str:
        name = element.name.strip()
        control = element.control_type.replace("Control", "").strip() or "Element"
        if name:
            return name
        if element.automation_id.strip():
            return f"{control} ({element.automation_id.strip()})"
        if element.class_name.strip():
            return f"{control} [{element.class_name.strip()}]"
        return ""
