"""Unit tests for AliasMapper."""

import pytest

from app.core.nlp.alias_mapper import AliasMapper


@pytest.fixture
def alias_mapper() -> AliasMapper:
    return AliasMapper()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("open text editor", "open notepad"),
        ("open the text editor", "open notepad"),
        ("open file manager", "open explorer"),
        ("open the file manager", "open explorer"),
        ("open task manager", "open task manager"),
        ("open web browser", "open chrome"),
        ("open browser", "open chrome"),
        ("open notepad", "open notepad"),
    ],
)
def test_map_application_aliases(
    alias_mapper: AliasMapper, raw: str, expected: str
) -> None:
    assert alias_mapper.map(raw) == expected
