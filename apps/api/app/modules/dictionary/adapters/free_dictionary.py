from typing import Any
from urllib.parse import quote

from app.modules.dictionary.adapters.base import (
    DictionaryAdapter,
    ProviderInvalidResponse,
    ProviderUnavailable,
)
from app.modules.dictionary.normalization import normalize_free_dictionary
from app.modules.dictionary.schemas import WordEntry

DEFAULT_BASE_URL = "https://api.dictionaryapi.dev/api/v2/entries/en"


class FreeDictionaryAdapter(DictionaryAdapter):
    """dictionaryapi.dev: free, keyless English dictionary (definitions, IPA, audio, examples,
    synonyms). Content comes from Wiktionary under CC BY-SA, so keep the source URLs attached
    when showing or storing it."""

    name = "free_dictionary"
    label = "Free Dictionary"
    purpose = "English definitions, IPA, audio, examples and synonyms (open data)"
    source_type = "dictionary"

    def __init__(self, client=None, *, base_url: str = DEFAULT_BASE_URL, **kwargs: Any) -> None:
        super().__init__(client, **kwargs)
        self.base_url = base_url.rstrip("/")

    async def fetch_raw(self, word: str) -> Any | None:
        response = await self._request("GET", f"{self.base_url}/{quote(word, safe='')}")
        if response.status_code == 404:
            return None  # "No Definitions Found"
        if response.status_code != 200:
            raise ProviderUnavailable(f"{self.label} returned HTTP {response.status_code}")
        data = self._json(response)
        if not isinstance(data, list):
            raise ProviderInvalidResponse(f"{self.label} returned an unexpected payload")
        return data

    def normalize(self, raw: Any, word: str) -> WordEntry | None:
        return normalize_free_dictionary(raw, word)