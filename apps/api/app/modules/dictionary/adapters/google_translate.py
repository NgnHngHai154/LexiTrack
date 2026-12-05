from typing import Any

from app.modules.dictionary.adapters.base import (
    DictionaryAdapter,
    ProviderInvalidResponse,
    ProviderUnavailable,
)
from app.modules.dictionary.normalization import normalize_google
from app.modules.dictionary.schemas import WordEntry

DEFAULT_URL = "https://translation.googleapis.com/language/translate/v2"


class GoogleTranslateAdapter(DictionaryAdapter):
    """Google Cloud Translation API (v2, "Basic"). Machine translation only: it produces one
    Vietnamese rendering of the whole word or phrase, not per-sense meanings."""

    name = "google"
    label = "Google Translate"
    purpose = "English to Vietnamese translation"
    source_type = "translation"

    def __init__(
        self,
        client=None,
        *,
        api_key: str | None,
        url: str = DEFAULT_URL,
        target: str = "vi",
        **kwargs: Any,
    ) -> None:
        super().__init__(client, **kwargs)
        self.api_key = api_key
        self.url = url
        self.target = target

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def translate(self, text: str, source: str = "en", target: str | None = None) -> Any:
        """Raw v2 response. Public so other features can translate in either direction
        (e.g. Vietnamese to English) without going through `lookup`."""
        response = await self._request(
            "POST",
            self.url,
            headers={"X-goog-api-key": self.api_key or ""},  # header keeps the key out of URLs/logs
            json={"q": text, "source": source, "target": target or self.target, "format": "text"},
        )
        if response.status_code in (401, 403):
            raise self._credentials_rejected(response)
        if response.status_code == 400:
            raise ProviderInvalidResponse(f"{self.label} rejected the request")
        if response.status_code != 200:
            raise ProviderUnavailable(f"{self.label} returned HTTP {response.status_code}")
        return self._json(response)

    async def fetch_raw(self, word: str) -> Any | None:
        return await self.translate(word)

    def normalize(self, raw: Any, word: str) -> WordEntry | None:
        return normalize_google(raw, word)