"""Unified dictionary schema (SDD §8.2). Field names deliberately match the vocabulary module's
sense fields so a result can be saved with minimal mapping: `examples[0]` becomes
`example_en` / `example_vi`, `synonyms`/`antonyms` become relations, `collocations` become
`CollocationIn.phrase`."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

SourceType = Literal["dictionary", "translation", "ai", "user"]
UnavailableReason = Literal[
    "timeout",
    "rate_limited",
    "unavailable",
    "invalid_response",
    "not_configured",
    "disabled",
    "unknown_source",
]


class PronunciationEntry(BaseModel):
    accent: Literal["UK", "US"] | None = None
    ipa: str | None = None
    audio_url: str | None = None


class ExampleEntry(BaseModel):
    sentence: str
    translation: str | None = None


class SourceRef(BaseModel):
    """Provenance of one field of a sense."""

    provider: str
    field: str
    source_type: SourceType = "dictionary"
    source_url: str | None = None
    is_ai_generated: bool = False
    # Dictionary data is not "verified" by us; AI output is flagged unverified (SDD §8.3).
    verification_status: Literal["unverified", "verified", "user_edited"] = "unverified"


class SenseEntry(BaseModel):
    part_of_speech: str | None = None
    meaning_vi: str | None = None
    definition_en: str | None = None
    cefr_level: Literal["A1", "A2", "B1", "B2", "C1", "C2"] | None = None
    pronunciations: list[PronunciationEntry] = Field(default_factory=list)
    collocations: list[str] = Field(default_factory=list)
    examples: list[ExampleEntry] = Field(default_factory=list)
    synonyms: list[str] = Field(default_factory=list)
    antonyms: list[str] = Field(default_factory=list)
    sources: list[SourceRef] = Field(default_factory=list)


class WordEntry(BaseModel):
    word: str
    # Whole-word Vietnamese translation (translation providers give one string, not per-sense).
    translation_vi: str | None = None
    senses: list[SenseEntry] = Field(default_factory=list)


class ProviderResult(BaseModel):
    provider: str
    source_type: SourceType
    is_ai_generated: bool = False
    status: Literal["ok", "not_found"]
    cached: bool = False
    fetched_at: datetime
    entry: WordEntry | None = None


class UnavailableSource(BaseModel):
    provider: str
    reason: UnavailableReason
    message: str


class SearchResponse(BaseModel):
    query: str
    normalized_query: str
    # One item per queried source, in priority order (SDD §8.3). The UI shows the source of each.
    results: list[ProviderResult]
    # Sources that failed or were not usable, so the UI can tell the user (FR-008).
    unavailable_sources: list[UnavailableSource]
    # Convenience combination of `results` using the SDD source priority. Never invents data.
    merged: WordEntry | None = None


class SourceInfo(BaseModel):
    name: str
    label: str
    source_type: SourceType
    is_ai_generated: bool
    enabled: bool  # configured and usable right now
    default: bool  # queried when the client does not pass `sources`
    purpose: str