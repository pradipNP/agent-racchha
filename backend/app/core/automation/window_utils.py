"""Windows window/process helpers for browser verification."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path


def chrome_process_exists() -> bool:
    """Return True when at least one chrome.exe process is running."""
    completed = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq chrome.exe"],
        capture_output=True,
        text=True,
        check=False,
    )
    output = completed.stdout.lower()
    return "chrome.exe" in output and "no tasks are running" not in output


def chrome_window_exists() -> bool:
    """Return True when at least one visible Chrome top-level window exists."""
    try:
        import win32gui
        import win32process
    except ImportError:
        return chrome_process_exists()

    chrome_pids = _list_process_ids("chrome.exe")
    if not chrome_pids:
        return False

    found = False

    def _callback(hwnd: int, _: object) -> bool:
        nonlocal found
        if not win32gui.IsWindowVisible(hwnd):
            return True
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid in chrome_pids:
            found = True
            return False
        return True

    win32gui.EnumWindows(_callback, None)
    return found


def chrome_window_exists_for_pids(process_ids: set[int]) -> bool:
    """Return True when a visible Chrome window belongs to one of the given PIDs."""
    if not process_ids:
        return False
    try:
        import win32gui
        import win32process
    except ImportError:
        return True

    found = False

    def _callback(hwnd: int, _: object) -> bool:
        nonlocal found
        if not win32gui.IsWindowVisible(hwnd):
            return True
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid in process_ids:
            found = True
            return False
        return True

    try:
        win32gui.EnumWindows(_callback, None)
    except Exception:
        return True
    return found


def list_chrome_pids_for_profile(profile_dir: Path) -> set[int]:
    """Return Chrome PIDs launched with the given user-data-dir profile."""
    profile_marker = str(profile_dir.resolve()).lower()
    script = (
        "Get-CimInstance Win32_Process -Filter \"name='chrome.exe'\" | "
        "Select-Object ProcessId, CommandLine | ConvertTo-Json -Compress"
    )
    completed = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if completed.returncode != 0 or not completed.stdout.strip():
        return set()

    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return set()

    if isinstance(payload, dict):
        entries = [payload]
    elif isinstance(payload, list):
        entries = payload
    else:
        return set()

    pids: set[int] = set()
    for entry in entries:
        command_line = str(entry.get("CommandLine", "")).lower()
        if profile_marker not in command_line:
            continue
        try:
            pids.add(int(entry["ProcessId"]))
        except (KeyError, TypeError, ValueError):
            continue
    return pids


def terminate_chrome_for_profile(profile_dir: Path) -> None:
    """Stop Chrome processes using the given user-data-dir profile."""
    for pid in list_chrome_pids_for_profile(profile_dir):
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            text=True,
            check=False,
        )


def _list_process_ids(image_name: str) -> set[int]:
    completed = subprocess.run(
        [
            "tasklist",
            "/FI",
            f"IMAGENAME eq {image_name}",
            "/FO",
            "CSV",
            "/NH",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    pids: set[int] = set()
    for line in completed.stdout.splitlines():
        parts = [part.strip('"') for part in line.split('","')]
        if len(parts) >= 2 and parts[0].lower() == image_name.lower():
            try:
                pids.add(int(parts[1]))
            except ValueError:
                continue
    return pids
