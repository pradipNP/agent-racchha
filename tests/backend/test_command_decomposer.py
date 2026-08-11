"""Tests for the command decomposer."""

from app.core.command_engine.decomposer import CommandDecomposer


def test_decompose_splits_sequential_known_commands() -> None:
    decomposer = CommandDecomposer()
    known_commands = ["hello raksha", "open notepad", "open calculator"]

    segments = decomposer.decompose("hello raksha open notepad", known_commands)

    assert segments == ["hello raksha", "open notepad"]


def test_decompose_returns_single_command_unchanged() -> None:
    decomposer = CommandDecomposer()
    known_commands = ["open notepad", "hello raksha"]

    segments = decomposer.decompose("open notepad", known_commands)

    assert segments == ["open notepad"]


def test_decompose_returns_whole_text_when_boundary_is_unknown() -> None:
    decomposer = CommandDecomposer()
    known_commands = ["hello raksha", "open notepad"]

    segments = decomposer.decompose("hello raksha open firefox", known_commands)

    assert segments == ["hello raksha open firefox"]


def test_decompose_prefers_longest_match() -> None:
    decomposer = CommandDecomposer()
    known_commands = ["open task manager", "open notepad"]

    segments = decomposer.decompose("open task manager", known_commands)

    assert segments == ["open task manager"]
