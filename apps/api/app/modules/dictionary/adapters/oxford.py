from typing import Any
from urllib.parse import quote

from app.modules.dictionary.adapters.base import DictionaryAdapter, ProviderUnavailable
from app.modules.dictionary.normalization import normalize_oxford
from app.modules.dictionary.schemas import WordEntry


class OxfordAdapter(DictionaryAdapter):
    """Oxford Dictionaries API v2 (https://developer.oxforddictionaries.com).

    Requires `app_id` / `app_key` from a plan that covers the entries endpoint. Oxford's terms may
    limit caching and storage of responses, which is why caching is off unless
    `cache_ttl_seconds` is set explicitly. Verify multi-word handling and the fields your plan
    returns against a real response before relying on them.
    """

    name = "oxford"
    label = "Oxford Dictionaries"
    purpose = "Definitions, IPA, audio, part of speech and examples"
    source_type = "dictionary"

    def __init__(
        self,
        client=None,
        *,
        app_id: str | None,
        app_key: str | None,
        base_url: str = "https://od-api.oxforddictionaries.com/api/v2",
        language: str = "en-gb",
        **kwargs: Any,
    ) -> None:
        super().__init__(client, **kwargs)
        self.app_id = app_id
        self.app_key = app_key
        self.base_url = base_url.rstrip("/")
        self.language = language

    @property
    def is_configured(self) -> bool:
        return bool(self.app_id and self.app_key)

    async def fetch_raw(self, word: str) -> Any | None:
        url = f"{self.base_url}/entries/{self.language}/{quote(word.lower(), safe='')}"
        response = await self._request(
            "GET",
            url,
            params={"strictMatch": "false"},
            headers={"app_id": self.app_id or "", "app_key": self.app_key or ""},
        )
        if response.status_code in (400, 404):
            return None
        if response.status_code in (401, 403):
            raise self._credentials_rejected(response)
        if response.status_code != 200:
            raise ProviderUnavailable(f"{self.label} returned HTTP {response.status_code}")
        return self._json(response)

    def normalize(self, raw: Any, word: str) -> WordEntry | None:
        return normalize_oxford(raw, word)