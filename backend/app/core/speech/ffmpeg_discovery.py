"""Discover FFmpeg/ffprobe executables for pydub audio decoding on Windows."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from pydub import AudioSegment

from app.core.speech.errors import SpeechDecoderUnavailableError

_configured = False
_configured_ffmpeg: Path | None = None
_configured_ffprobe: Path | None = None
_prepended_bin_dir: Path | None = None


def discover_ffmpeg_executable(explicit_path: str | None = None) -> Path | None:
    """Return the first usable ffmpeg executable on this machine."""
    candidates: list[Path] = []

    if explicit_path:
        candidates.extend(_paths_from_setting(explicit_path, executable_name="ffmpeg"))

    for env_var in ("FFMPEG_PATH", "FFMPEG_BINARY"):
        env_value = os.environ.get(env_var)
        if env_value:
            candidates.extend(_paths_from_setting(env_value, executable_name="ffmpeg"))

    which = shutil.which("ffmpeg")
    if which:
        candidates.append(Path(which))

    program_files = os.environ.get("ProgramFiles")
    program_files_x86 = os.environ.get("ProgramFiles(x86)")
    local_app_data = os.environ.get("LOCALAPPDATA")

    search_dirs: list[Path] = []
    if program_files:
        search_dirs.append(Path(program_files) / "ffmpeg" / "bin")
    if program_files_x86:
        search_dirs.append(Path(program_files_x86) / "ffmpeg" / "bin")
    if local_app_data:
        search_dirs.extend(
            [
                Path(local_app_data) / "Programs" / "ffmpeg" / "bin",
                Path(local_app_data) / "Microsoft" / "WinGet" / "Links",
            ]
        )
    search_dirs.append(Path("C:/ffmpeg/bin"))

    for directory in search_dirs:
        candidates.append(directory / "ffmpeg.exe")

    if local_app_data:
        winget_packages = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
        if winget_packages.is_dir():
            for package_dir in winget_packages.glob("*FFmpeg*"):
                candidates.extend(package_dir.rglob("ffmpeg.exe"))

    seen: set[Path] = set()
    for candidate in candidates:
        resolved = _resolve_existing_executable(candidate)
        if resolved is None or resolved in seen:
            continue
        seen.add(resolved)
        return resolved

    return None


def discover_ffprobe_executable(
    ffmpeg_executable: Path,
    explicit_path: str | None = None,
) -> Path | None:
    """Return ffprobe adjacent to ffmpeg or from PATH."""
    candidates: list[Path] = []

    if explicit_path:
        candidates.extend(_paths_from_setting(explicit_path, executable_name="ffprobe"))

    for env_var in ("FFPROBE_PATH", "FFPROBE_BINARY"):
        env_value = os.environ.get(env_var)
        if env_value:
            candidates.extend(_paths_from_setting(env_value, executable_name="ffprobe"))

    candidates.append(ffmpeg_executable.parent / "ffprobe.exe")

    which = shutil.which("ffprobe")
    if which:
        candidates.append(Path(which))

    seen: set[Path] = set()
    for candidate in candidates:
        resolved = _resolve_existing_executable(candidate)
        if resolved is None or resolved in seen:
            continue
        seen.add(resolved)
        return resolved

    return None


def ensure_pydub_ffmpeg_configured(explicit_ffmpeg_path: str | None = None) -> tuple[Path, Path]:
    """
    Configure pydub's ffmpeg/ffprobe locations once per process.

    Raises SpeechDecoderUnavailableError when decoding dependencies are missing.
    """
    global _configured, _configured_ffmpeg, _configured_ffprobe
    if _configured and _configured_ffmpeg is not None and _configured_ffprobe is not None:
        return _configured_ffmpeg, _configured_ffprobe

    ffmpeg = discover_ffmpeg_executable(explicit_ffmpeg_path)
    if ffmpeg is None:
        raise SpeechDecoderUnavailableError(_missing_ffmpeg_message())

    ffprobe = discover_ffprobe_executable(ffmpeg, explicit_ffmpeg_path)
    if ffprobe is None:
        raise SpeechDecoderUnavailableError(_missing_ffprobe_message(ffmpeg))

    AudioSegment.converter = str(ffmpeg)
    _prepend_bin_dir_to_path(ffmpeg.parent)
    _configured = True
    _configured_ffmpeg = ffmpeg
    _configured_ffprobe = ffprobe
    return ffmpeg, ffprobe


def reset_pydub_ffmpeg_configuration() -> None:
    """Reset cached pydub configuration (for tests)."""
    global _configured, _configured_ffmpeg, _configured_ffprobe, _prepended_bin_dir
    if _prepended_bin_dir is not None:
        _remove_bin_dir_from_path(_prepended_bin_dir)
    _configured = False
    _configured_ffmpeg = None
    _configured_ffprobe = None
    _prepended_bin_dir = None
    AudioSegment.converter = "ffmpeg"


def _paths_from_setting(value: str, *, executable_name: str) -> list[Path]:
    raw = value.strip().strip('"')
    if not raw:
        return []

    path = Path(raw)
    if path.suffix.lower() == ".exe" and executable_name in path.name.lower():
        return [path]
    if path.is_dir():
        return [path / f"{executable_name}.exe", path / executable_name]
    return [path]


def _prepend_bin_dir_to_path(bin_dir: Path) -> None:
    """Prepend an FFmpeg bin directory to the current process PATH once."""
    global _prepended_bin_dir
    normalized = str(bin_dir.resolve())
    entries = [entry for entry in os.environ.get("PATH", "").split(os.pathsep) if entry]

    if entries and Path(entries[0]).resolve() == bin_dir.resolve():
        _prepended_bin_dir = bin_dir.resolve()
        return

    entries = [
        entry
        for entry in entries
        if Path(entry).resolve() != bin_dir.resolve()
    ]
    os.environ["PATH"] = normalized + os.pathsep + os.pathsep.join(entries)
    _prepended_bin_dir = bin_dir.resolve()


def _remove_bin_dir_from_path(bin_dir: Path) -> None:
    """Remove a previously prepended FFmpeg bin directory from PATH."""
    normalized = str(bin_dir.resolve())
    entries = [
        entry
        for entry in os.environ.get("PATH", "").split(os.pathsep)
        if entry and Path(entry).resolve() != bin_dir.resolve()
    ]
    os.environ["PATH"] = os.pathsep.join(entries)


def _resolve_existing_executable(candidate: Path) -> Path | None:
    try:
        if candidate.is_file():
            return candidate.resolve()
    except OSError:
        return None
    return None


def _missing_ffmpeg_message() -> str:
    return (
        "FFmpeg is required to decode WebM/Opus recordings but was not found. "
        "Install FFmpeg and ensure ffmpeg.exe is on PATH, or set FFMPEG_PATH to "
        "the ffmpeg bin directory or ffmpeg.exe location."
    )


def _missing_ffprobe_message(ffmpeg_executable: Path) -> str:
    return (
        "FFprobe is required to decode WebM/Opus recordings but was not found. "
        f"FFmpeg was discovered at '{ffmpeg_executable}', but ffprobe.exe is missing. "
        "Install a complete FFmpeg build or add ffprobe.exe to PATH."
    )
