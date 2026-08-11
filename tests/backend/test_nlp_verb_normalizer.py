"""Unit tests for VerbNormalizer."""

import pytest

from app.core.nlp.verb_normalizer import VerbNormalizer


@pytest.fixture
def verb_normalizer() -> VerbNormalizer:
    return VerbNormalizer()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("launch notepad", "open notepad"),
        ("start calculator", "open calculator"),
        ("run paint", "open paint"),
        ("execute explorer", "open explorer"),
        ("open settings", "open settings"),
    ],
)
def test_normalize_verb_synonyms(
    verb_normalizer: VerbNormalizer, raw: str, expected: str
) -> None:
    assert verb_normalizer.normalize(raw) == expected
