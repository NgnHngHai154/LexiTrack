"""Lookup cache keyed by (provider, normalised word).

Caching failures never break a lookup: every backend error is logged and treated as a miss.
Negative results ("provider has no entry") are cached too, with a shorter TTL.
"""

import json
import logging
import time
from abc import ABC, abstractmethod
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime

from app.core.config import Settings
from app.core.utils import utcnow
from app.modules.dictionary.schemas import WordEntry

logger = logging.getLogger(__name__)

KEY_VERSION = "v1"  # bump when WordEntry's shape changes incompatibly


@dataclass
class CacheEntry:
    entry: WordEntry | None  # None = cached "not found"
    fetched_at: datetime


def cache_key(provider: str, normalized_word: str) -> str:
    return f"dict:{KEY_VERSION}:{provider}:{normalized_word}"


def _dump(entry: WordEntry | None, fetched_at: datetime) -> str:
    return json.dumps(
        {
            "fetched_at": fetched_at.isoformat(),
            "entry": entry.model_dump(mode="json") if entry is not None else None,
        }
    )


def _load(payload: str | bytes) -> CacheEntry:
    data = json.loads(payload)
    raw = data.get("entry")
    return CacheEntry(
        entry=WordEntry.model_validate(raw) if raw is not None else None,
        fetched_at=datetime.fromisoformat(data["fetched_at"]),
    )


class DictionaryCache(ABC):
    @abstractmethod
    async def get(self, provider: str, normalized_word: str) -> CacheEntry | None: ...

    @abstractmethod
    async def set(
        self, provider: str, normalized_word: str, entry: WordEntry | None, ttl_seconds: int
    ) -> None: ...

    async def close(self) -> None:  # pragma: no cover - default no-op
        return None


class InMemoryTTLCache(DictionaryCache):
    """Per-process cache for development and single-worker deployments."""

    def __init__(self, max_items: int = 2000) -> None:
        self.max_items = max_items
        self._items: OrderedDict[str, tuple[float, str]] = OrderedDict()

    async def get(self, provider: str, normalized_word: str) -> CacheEntry | None:
        key = cache_key(provider, normalized_word)
        item = self._items.get(key)
        if item is None:
            return None
        expires_at, payload = item
        if expires_at <= time.monotonic():
            self._items.pop(key, None)
            return None
        self._items.move_to_end(key)
        try:
            return _load(payload)
        except (ValueError, KeyError, TypeError):
            self._items.pop(key, None)
            return None

    async def set(
        self, provider: str, normalized_word: str, entry: WordEntry | None, ttl_seconds: int
    ) -> None:
        if ttl_seconds <= 0:
            return
        key = cache_key(provider, normalized_word)
        self._items[key] = (time.monotonic() + ttl_seconds, _dump(entry, utcnow()))
        self._items.move_to_end(key)
        while len(self._items) > self.max_items:
            self._items.popitem(last=False)


class RedisCache(DictionaryCache):
    def __init__(self, url: str) -> None:
        import redis.asyncio as redis  # imported lazily so Redis stays an optional dependency

        self._redis = redis.from_url(url, decode_responses=True)

    async def get(self, provider: str, normalized_word: str) -> CacheEntry | None:
        try:
            payload = await self._redis.get(cache_key(provider, normalized_word))
            return _load(payload) if payload else None
        except Exception as exc:  # noqa: BLE001 - a broken cache must not break lookups
            logger.warning("dictionary cache read failed: %s", exc)
            return None

    async def set(
        self, provider: str, normalized_word: str, entry: WordEntry | None, ttl_seconds: int
    ) -> None:
        if ttl_seconds <= 0:
            return
        try:
            await self._redis.set(
                cache_key(provider, normalized_word), _dump(entry, utcnow()), ex=ttl_seconds
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("dictionary cache write failed: %s", exc)

    async def close(self) -> None:
        try:
            await self._redis.aclose()
        except Exception as exc:  # noqa: BLE001
            logger.warning("dictionary cache close failed: %s", exc)


def make_cache(settings: Settings) -> DictionaryCache:
    if settings.redis_url:
        try:
            return RedisCache(settings.redis_url)
        except ImportError:
            logger.warning("redis package not installed; using in-memory dictionary cache")
    return InMemoryTTLCache()