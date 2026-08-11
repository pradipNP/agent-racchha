"""Rule-based natural language processor for command normalization."""

from __future__ import annotations

from app.core.logger.logger import get_logger
from app.core.nlp.alias_mapper import AliasMapper
from app.core.nlp.normalizer import TextNormalizer
from app.core.nlp.phrase_filter import PhraseFilter
from app.core.nlp.verb_normalizer import VerbNormalizer


class RuleBasedLanguageProcessor:
    """
    Deterministic NLP pipeline that converts conversational input into
    normalized commands understood by the Command Engine.
    """

    def __init__(
        self,
        normalizer: TextNormalizer | None = None,
        phrase_filter: PhraseFilter | None = None,
        verb_normalizer: VerbNormalizer | None = None,
        alias_mapper: AliasMapper | None = None,
    ) -> None:
        self._normalizer = normalizer or TextNormalizer()
        self._phrase_filter = phrase_filter or PhraseFilter()
        self._verb_normalizer = verb_normalizer or VerbNormalizer()
        self._alias_mapper = alias_mapper or AliasMapper()
        self._logger = get_logger(__name__)

    def process(self, raw_text: str) -> str:
        text = raw_text

        text = self._normalizer.normalize(text)
        text = self._phrase_filter.filter(text)
        text = self._verb_normalizer.normalize(text)
        text = self._alias_mapper.map(text)

        self._logger.info("NLP normalized '%s' -> '%s'", raw_text, text)
        return text

    def prepare_for_decomposition(self, raw_text: str) -> str:
        return self._normalizer.normalize(raw_text)
