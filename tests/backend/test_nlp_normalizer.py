"""Unit tests for TextNormalizer."""

import pytest

from app.core.nlp.normalizer import TextNormalizer


@pytest.fixture
def normalizer() -> TextNormalizer:
    return TextNormalizer()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Open Notepad", "open notepad"),
        ("  open   notepad  ", "open notepad"),
        ("Please, open notepad!", "please open notepad"),
        ("launch\tcalculator", "launch calculator"),
    ],
)
def test_normalize_lowercase_whitespace_and_punctuation(
    normalizer: TextNormalizer, raw: str, expected: str
) -> None:
    assert normalizer.normalize(raw) == expected


def test_normalize_empty_string(normalizer: TextNormalizer) -> None:
    assert normalizer.normalize("") == ""
