import asyncio
from typing import Any

from app.modules.dictionary.adapters.base import DictionaryAdapter, ProviderError
from app.modules.dictionary.schemas import WordEntry

_MOCK_DATA: dict[str, dict[str, Any]] = {
    "meticulous": {
        "word": "meticulous",
        "translation_vi": "tỉ mỉ, cẩn thận",
        "senses": [
            {
                "part_of_speech": "adjective",
                "meaning_vi": "tỉ mỉ, cẩn thận",
                "definition_en": "Showing great attention to detail; very careful and precise.",
                "cefr_level": "C1",
                "pronunciations": [
                    {"accent": "UK", "ipa": "/məˈtɪkjələs/", "audio_url": None},
                    {"accent": "US", "ipa": "/məˈtɪkjələs/", "audio_url": None},
                ],
                "collocations": ["meticulous planning", "meticulous attention to detail"],
                "examples": [
                    {
                        "sentence": "She is meticulous about her work.",
                        "translation": "Cô ấy rất tỉ mỉ trong công việc.",
                    }
                ],
                "synonyms": ["careful", "thorough", "painstaking"],
                "antonyms": ["careless", "sloppy"],
                "sources": [
                    {"provider": "mock", "field": "definition_en", "source_type": "dictionary"}
                ],
            }
        ],
    },
    "run": {
        "word": "run",
        "senses": [
            {
                "part_of_speech": "verb",
                "definition_en": "Move at a speed faster than a walk.",
                "cefr_level": "A1",
                "examples": [{"sentence": "I run every morning."}],
            },
            {
                "part_of_speech": "noun",
                "definition_en": "An act of running.",
                "cefr_level": "A2",
                "examples": [{"sentence": "We went for a run."}],
            },
        ],
    },
}


class MockAdapter(DictionaryAdapter):
    """Deterministic offline provider for local development and tests.

    `fail_with` makes every lookup raise that ProviderError; `delay` simulates a slow provider
    (use it to exercise timeouts). `calls` counts fetches (useful for cache tests).
    """

    name = "mock"
    label = "Mock Dictionary"
    purpose = "Offline sample data for development and tests"
    source_type = "dictionary"

    def __init__(
        self,
        *,
        data: dict[str, dict[str, Any]] | None = None,
        fail_with: ProviderError | None = None,
        delay: float = 0.0,
        cache_ttl_seconds: int | None = None,
    ) -> None:
        super().__init__(None, cache_ttl_seconds=cache_ttl_seconds)
        self.data = data if data is not None else _MOCK_DATA
        self.fail_with = fail_with
        self.delay = delay
        self.calls = 0

    async def fetch_raw(self, word: str) -> Any | None:
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail_with is not None:
            raise self.fail_with
        return self.data.get(word.strip().casefold())

    def normalize(self, raw: Any, word: str) -> WordEntry | None:
        return WordEntry.model_validate(raw)