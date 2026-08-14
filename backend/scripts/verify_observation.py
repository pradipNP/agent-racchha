"""Read-only Windows observation verification for Phase 2A."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.observation.service import ObservationService  # noqa: E402


def main() -> int:
    if sys.platform != "win32":
        print("Windows-only observation verification.")
        return 1

    print("=== Racchha Observation Verification ===\n")
    snapshot = ObservationService().capture(include_tree=True)

    foreground = snapshot.foreground
    if foreground:
        print("Foreground:")
        print(f"  process: {foreground.process_name or 'unknown'}")
        print(f"  title: {foreground.title}")
        print(f"  state: {foreground.window_state or 'unknown'}")
        if foreground.executable:
            print(f"  executable: {foreground.executable}")
    else:
        print("Foreground:\n  (none)")

    if snapshot.windows:
        print("\nWindows:")
        for index, window in enumerate(snapshot.windows[:10], start=1):
            marker = " *" if window.is_foreground else ""
            print(f"  {index}. {window.process_name or 'unknown'} | {window.title}{marker}")

    if snapshot.filesystem:
        print("\nExplorer:")
        if snapshot.filesystem.current_path:
            print(f"  current_path: {snapshot.filesystem.current_path}")
            print(f"  source: {snapshot.filesystem.source}")
        else:
            print("  current_path: unknown")

    if snapshot.ui_elements_flat:
        print("\nUI elements:")
        seen: set[str] = set()
        count = 0
        for element in snapshot.ui_elements_flat:
            label = element.name.strip() or element.automation_id.strip() or element.control_type
            if not label or label.lower() in seen:
                continue
            seen.add(label.lower())
            count += 1
            print(f"  {count}. {label}")
            if count >= 25:
                break

    print("\nSummary:")
    for line in snapshot.summary.splitlines():
        print(f"  {line}")

    print(f"\nCaptured at: {snapshot.captured_at.isoformat()}")
    print(f"UI nodes collected: {len(snapshot.ui_elements_flat)}")
    print(f"Summary length: {len(snapshot.summary)} chars")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
