import asyncio
import logging
import re
from collections.abc import Sequence

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import BadRequestError
from app.core.utils import normalize_word, utcnow
from app.modules.dictionary.adapters.base import DictionaryAdapter, ProviderError
from app.modules.dictionary.adapters.free_dictionary import FreeDictionaryAdapter
from app.modules.dictionary.adapters.google_translate import GoogleTranslateAdapter
from app.modules.dictionary.adapters.mock import MockAdapter
from app.modules.dictionary.adapters.oxford import OxfordAdapter
from app.modules.dictionary.cache import DictionaryCache, make_cache
from app.modules.dictionary.normalization import merge_entries
from app.modules.dictionary.schemas import (
    ProviderResult,
    SearchResponse,
    SourceInfo,
    UnavailableSource,
)

logger = logging.getLogger(__name__)

# Merge / display order (SDD §8.3): dictionaries, then translation, then AI.
PRIORITY = ["oxford", "free_dictionary", "mock", "google", "gpt", "gemini"]
# Names clients may request even though no adapter ships for them yet (AI adapters come later).
KNOWN_SOURCES = set(PRIORITY)
MAX_QUERY_LENGTH = 100


class DictionaryService:
    def __init__(
        self,
        adapters: Sequence[DictionaryAdapter],
        cache: DictionaryCache,
        *,
        timeout_seconds: float = 8.0,
        negative_ttl_seconds: int = 3600,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.adapters = {a.name: a for a in adapters}
        self.cache = cache
        self.timeout = timeout_seconds
        self.negative_ttl = negative_ttl_seconds
        self._http_client = http_client

    # ------------------------------------------------------------------ public API
    def sources(self) -> list[SourceInfo]:
        infos: list[SourceInfo] = []
        for name in self._ordered(KNOWN_SOURCES):
            adapter = self.adapters.get(name)
            if adapter is None:
                infos.append(
                    SourceInfo(
                        name=name,
                        label=name.upper() if name == "gpt" else name.capitalize(),
                        source_type="ai",
                        is_ai_generated=True,
                        enabled=False,
                        default=False,
                        purpose="AI explanations (not available yet)",
                    )
                )
                continue
            infos.append(
                SourceInfo(
                    name=name,
                    label=adapter.label,
                    source_type=adapter.source_type,
                    is_ai_generated=adapter.is_ai_generated,
                    enabled=adapter.is_configured,
                    default=adapter.is_configured and not adapter.is_ai_generated,
                    purpose=adapter.purpose,
                )
            )
        return infos

    async def search(self, query: str, sources: Sequence[str] | None = None) -> SearchResponse:
        cleaned = " ".join(query.split())
        if not cleaned or len(cleaned) > MAX_QUERY_LENGTH or not any(c.isalpha() for c in cleaned):
            raise BadRequestError(
                f"Query must contain letters and be at most {MAX_QUERY_LENGTH} characters",
                "INVALID_QUERY",
            )
        normalized = normalize_word(cleaned)

        selected, unavailable = self._select(sources)
        outcomes = await asyncio.gather(*(self._lookup(a, normalized) for a in selected))

        results: list[ProviderResult] = []
        for outcome in outcomes:
            if isinstance(outcome, UnavailableSource):
                unavailable.append(outcome)
            else:
                results.append(outcome)

        results.sort(key=self._rank_result)
        unavailable.sort(key=lambda u: self._rank(u.provider))
        merged = merge_entries([(r.provider, r.entry) for r in results if r.entry is not None])
        return SearchResponse(
            query=cleaned,
            normalized_query=normalized,
            results=results,
            unavailable_sources=unavailable,
            merged=merged,
        )

    async def close(self) -> None:
        await self.cache.close()
        if self._http_client is not None:
            await self._http_client.aclose()

    # ------------------------------------------------------------------ internals
    def _select(
        self, requested: Sequence[str] | None
    ) -> tuple[list[DictionaryAdapter], list[UnavailableSource]]:
        unavailable: list[UnavailableSource] = []

        if not requested:
            # Default: every configured non-AI source. Unconfigured ones are skipped silently
            # (they were never enabled); AI sources only run when explicitly requested.
            chosen = [
                self.adapters[n]
                for n in self._ordered(self.adapters)
                if self.adapters[n].is_configured and not self.adapters[n].is_ai_generated
            ]
            return chosen, unavailable

        names = list(dict.fromkeys(n.strip().lower() for n in requested if n.strip()))
        unknown = [n for n in names if n not in KNOWN_SOURCES]
        if unknown:
            raise BadRequestError(
                f"Unknown source(s): {', '.join(unknown)}. Valid: {', '.join(PRIORITY)}",
                "UNKNOWN_SOURCE",
            )

        chosen: list[DictionaryAdapter] = []
        for name in self._ordered(names):
            adapter = self.adapters.get(name)
            if adapter is None:
                unavailable.append(
                    UnavailableSource(
                        provider=name,
                        reason="not_configured",
                        message=f"{name} is not available in this deployment",
                    )
                )
            elif not adapter.is_configured:
                unavailable.append(
                    UnavailableSource(
                        provider=name,
                        reason="not_configured",
                        message=f"{adapter.label} is not configured",
                    )
                )
            else:
                chosen.append(adapter)
        return chosen, unavailable

    async def _lookup(
        self, adapter: DictionaryAdapter, normalized: str
    ) -> ProviderResult | UnavailableSource:
        ttl = adapter.cache_ttl_seconds or 0

        if ttl > 0:
            hit = await self.cache.get(adapter.name, normalized)
            if hit is not None:
                return self._result(adapter, hit.entry, hit.fetched_at, cached=True)

        try:
            entry = await asyncio.wait_for(adapter.lookup(normalized), timeout=self.timeout)
        except TimeoutError:
            return self._unavailable(adapter, "timeout", f"{adapter.label} timed out")
        except ProviderError as exc:
            logger.warning("provider %s failed: %s (%s)", adapter.name, exc, exc.reason)
            return self._unavailable(adapter, exc.reason, str(exc) or f"{adapter.label} failed")
        except Exception:  # noqa: BLE001 - one broken provider must not fail the whole search
            logger.exception("provider %s crashed", adapter.name)
            return self._unavailable(
                adapter, "unavailable", f"{adapter.label} is temporarily unavailable"
            )

        fetched_at = utcnow()
        if ttl > 0:
            await self.cache.set(
                adapter.name, normalized, entry, ttl if entry is not None else min(ttl, self.negative_ttl)
            )
        return self._result(adapter, entry, fetched_at, cached=False)

    @staticmethod
    def _result(adapter: DictionaryAdapter, entry, fetched_at, *, cached: bool) -> ProviderResult:
        return ProviderResult(
            provider=adapter.name,
            source_type=adapter.source_type,
            is_ai_generated=adapter.is_ai_generated,
            status="ok" if entry is not None else "not_found",
            cached=cached,
            fetched_at=fetched_at,
            entry=entry,
        )

    @staticmethod
    def _unavailable(adapter: DictionaryAdapter, reason: str, message: str) -> UnavailableSource:
        return UnavailableSource(provider=adapter.name, reason=reason, message=message)  # type: ignore[arg-type]

    @staticmethod
    def _rank(name: str) -> int:
        return PRIORITY.index(name) if name in PRIORITY else len(PRIORITY)

    def _rank_result(self, result: ProviderResult) -> int:
        return self._rank(result.provider)

    def _ordered(self, names) -> list[str]:
        return sorted(names, key=self._rank)


# ---------------------------------------------------------------------- construction
def build_dictionary_service(settings: Settings | None = None) -> DictionaryService:
    settings = settings or get_settings()
    client = httpx.AsyncClient(
        headers={"User-Agent": "LexiTrack/1.0 (+vocabulary learning app)"},
        limits=httpx.Limits(max_connections=50, max_keepalive_connections=10),
        follow_redirects=False,
    )
    common = {
        "timeout": settings.dictionary_timeout_seconds,
        "max_retries": settings.dictionary_max_retries,
    }
    adapters: list[DictionaryAdapter] = []
    if settings.free_dictionary_enabled:
        adapters.append(
            FreeDictionaryAdapter(
                client,
                base_url=settings.free_dictionary_base_url,
                cache_ttl_seconds=settings.dictionary_cache_ttl_seconds,
                **common,
            )
        )
    # Registered even when unconfigured so /dictionary/sources can report them as not enabled.
    adapters.append(
        OxfordAdapter(
            client,
            app_id=settings.oxford_app_id,
            app_key=settings.oxford_app_key,
            base_url=settings.oxford_base_url,
            language=settings.oxford_language,
            cache_ttl_seconds=settings.oxford_cache_ttl_seconds,
            **common,
        )
    )
    adapters.append(
        GoogleTranslateAdapter(
            client,
            api_key=settings.google_translate_api_key,
            url=settings.google_translate_url,
            cache_ttl_seconds=settings.translation_cache_ttl_seconds,
            **common,
        )
    )
    if settings.mock_dictionary_enabled:
        adapters.append(MockAdapter(cache_ttl_seconds=settings.dictionary_cache_ttl_seconds))

    return DictionaryService(
        adapters,
        make_cache(settings),
        # Overall per-provider budget: one retry's worth on top of the per-request timeout.
        timeout_seconds=settings.dictionary_timeout_seconds * 2,
        negative_ttl_seconds=settings.dictionary_negative_cache_ttl_seconds,
        http_client=client,
    )