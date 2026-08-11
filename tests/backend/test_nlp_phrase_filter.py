"""Unit tests for PhraseFilter."""

import pytest

from app.core.nlp.phrase_filter import PhraseFilter


@pytest.fixture
def phrase_filter() -> PhraseFilter:
    return PhraseFilter()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("please open notepad", "open notepad"),
        ("can you open notepad", "open notepad"),
        ("could you please launch calculator", "launch calculator"),
        ("would you start paint", "start paint"),
        ("kindly run explorer", "run explorer"),
        ("open notepad", "open notepad"),
    ],
)
def test_filter_removes_polite_phrases(
    phrase_filter: PhraseFilter, raw: str, expected: str
) -> None:
    assert phrase_filter.filter(raw) == expected
