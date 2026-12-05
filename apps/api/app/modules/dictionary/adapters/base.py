import asyncio
import logging
import random
from abc import ABC, abstractmethod
from typing import Any, ClassVar, Literal

import httpx

from app.modules.dictionary.schemas import WordEntry

logger = logging.getLogger(__name__)


class ProviderError(Exception):
    """Base class. `reason` maps 1:1 onto UnavailableSource.reason."""

    reason: ClassVar[str] = "unavailable"


class ProviderTimeout(ProviderError):
    reason = "timeout"


class ProviderRateLimited(ProviderError):
    reason = "rate_limited"


class ProviderUnavailable(ProviderError):
    reason = "unavailable"


class ProviderInvalidResponse(ProviderError):
    reason = "invalid_response"


class ProviderNotConfigured(ProviderError):
    reason = "not_configured"


class DictionaryAdapter(ABC):
    """One adapter per provider (SDD §8.1, Adapter Pattern).

    Subclasses implement `fetch_raw` (I/O only) and `normalize` (pure mapping onto WordEntry).
    Adapters talk to providers' official APIs only: no scraping.
    """

    name: ClassVar[str]
    label: ClassVar[str]
    purpose: ClassVar[str]
    source_type: ClassVar[Literal["dictionary", "translation", "ai"]] = "dictionary"
    is_ai_generated: ClassVar[bool] = False

    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        *,
        timeout: float = 8.0,
        max_retries: int = 2,
        cache_ttl_seconds: int | None = None,
    ) -> None:
        self.client = client
        self.timeout = timeout
        self.max_retries = max_retries
        # None / 0 disables caching of this provider's responses (e.g. restrictive terms).
        self.cache_ttl_seconds = cache_ttl_seconds

    # ------------------------------------------------------------------ public API
    @property
    def is_configured(self) -> bool:
        return True

    async def lookup(self, word: str) -> WordEntry | None:
        """Returns the normalised entry, or None when the provider has no entry for `word`.
        Raises ProviderError subclasses on failure."""
        if not self.is_configured:
            raise ProviderNotConfigured(f"{self.label} is not configured")
        raw = await self.fetch_raw(word)
        if raw is None:
            return None
        try:
            entry = self.normalize(raw, word)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
            logger.warning("%s: could not normalise response for %r: %s", self.name, word, exc)
            raise ProviderInvalidResponse(f"{self.label} returned an unexpected response") from exc
        if entry is None or not (entry.senses or entry.translation_vi):
            return None
        return entry

    # ------------------------------------------------------------------ to implement
    @abstractmethod
    async def fetch_raw(self, word: str) -> Any | None:
        """Raw decoded JSON, or None for "no entry"."""

    @abstractmethod
    def normalize(self, raw: Any, word: str) -> WordEntry | None:
        """Pure mapping onto the unified schema (delegate to normalization.py)."""

    # ------------------------------------------------------------------ helpers
    async def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """HTTP call with timeout, retry and exponential backoff.

        Retries timeouts, transport errors, 429 and 5xx (honouring a short Retry-After).
        Returns any other response, including 4xx, for the caller to interpret.
        """
        if self.client is None:
            raise ProviderUnavailable(f"{self.label}: no HTTP client available")

        last: ProviderError = ProviderUnavailable(f"{self.label} is unavailable")
        for attempt in range(self.max_retries + 1):
            delay = 0.4 * (2**attempt) + random.uniform(0, 0.2)
            try:
                response = await self.client.request(method, url, timeout=self.timeout, **kwargs)
            except httpx.TimeoutException:
                last = ProviderTimeout(f"{self.label} timed out")
            except httpx.TransportError as exc:
                last = ProviderUnavailable(f"{self.label} is unreachable")
                logger.warning("%s transport error: %s", self.name, exc)
            else:
                if response.status_code == 429:
                    last = ProviderRateLimited(f"{self.label} rate limit reached")
                    delay = max(delay, min(_retry_after(response), 5.0))
                elif response.status_code >= 500:
                    last = ProviderUnavailable(f"{self.label} returned HTTP {response.status_code}")
                else:
                    return response
            if attempt < self.max_retries:
                await asyncio.sleep(delay)
        raise last

    def _json(self, response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderInvalidResponse(f"{self.label} returned invalid JSON") from exc

    def _credentials_rejected(self, response: httpx.Response) -> ProviderUnavailable:
        logger.error("%s rejected our credentials (HTTP %s)", self.name, response.status_code)
        return ProviderUnavailable(f"{self.label} rejected the configured credentials")


def _retry_after(response: httpx.Response) -> float:
    try:
        return float(response.headers.get("Retry-After", "0"))
    except ValueError:
        return 0.0