import uuid
from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
)

CefrLevel = Literal["A1", "A2", "B1", "B2", "C1", "C2"]
DifficultyLevel = Literal["easy", "medium", "hard"]
Accent = Literal["UK", "US"]
RelationType = Literal["synonym", "antonym", "word_family"]
LearningStatus = Literal["New", "Learning", "Review", "Mastered", "Archived"]
SourceType = Literal["dictionary", "translation", "ai", "user"]
VerificationStatus = Literal["unverified", "verified", "user_edited"]


def _blank_to_none(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


# Optional text field: strips whitespace and turns "" into None.
OptText = Annotated[str | None, BeforeValidator(_blank_to_none), Field(max_length=5000)]
OptShort = Annotated[str | None, BeforeValidator(_blank_to_none), Field(max_length=255)]


# --------------------------------------------------------------------------- sense parts
class PronunciationIn(BaseModel):
    accent: Accent | None = None
    ipa: OptShort = None
    audio_url: OptText = None
    source_name: Annotated[str | None, BeforeValidator(_blank_to_none), Field(max_length=50)] = None


class RelationIn(BaseModel):
    relation_type: RelationType
    related_word: Annotated[str, Field(min_length=1, max_length=255)]

    @field_validator("related_word")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("related_word must not be blank")
        return v


class CollocationIn(BaseModel):
    phrase: Annotated[str, Field(min_length=1, max_length=255)]
    meaning: OptText = None
    example: OptText = None

    @field_validator("phrase")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("phrase must not be blank")
        return v


class SourceIn(BaseModel):
    provider: Annotated[str, Field(min_length=1, max_length=32)]
    source_type: SourceType = "dictionary"
    field_name: Annotated[str | None, BeforeValidator(_blank_to_none), Field(max_length=50)] = None
    source_url: OptText = None
    is_ai_generated: bool = False
    verification_status: VerificationStatus = "unverified"


class SenseIn(BaseModel):
    # Present when updating an existing sense; omitted for new ones.
    id: uuid.UUID | None = None
    part_of_speech: Annotated[
        str | None, BeforeValidator(_blank_to_none), Field(max_length=50)
    ] = None
    meaning_vi: OptText = None
    definition_en: OptText = None
    cefr_level: CefrLevel | None = None
    difficulty_level: DifficultyLevel | None = None
    example_en: OptText = None
    example_vi: OptText = None
    pronunciations: list[PronunciationIn] = Field(default_factory=list, max_length=10)
    relations: list[RelationIn] = Field(default_factory=list, max_length=100)
    collocations: list[CollocationIn] = Field(default_factory=list, max_length=100)
    sources: list[SourceIn] = Field(default_factory=list, max_length=50)


class _ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PronunciationOut(_ORM):
    accent: Accent | None
    ipa: str | None
    audio_url: str | None
    source_name: str | None


class RelationOut(_ORM):
    relation_type: RelationType
    related_word: str


class CollocationOut(_ORM):
    phrase: str
    meaning: str | None
    example: str | None


class SourceOut(_ORM):
    provider: str
    source_type: SourceType
    field_name: str | None
    source_url: str | None
    is_ai_generated: bool
    verification_status: VerificationStatus
    fetched_at: datetime
    updated_at: datetime


class SenseOut(_ORM):
    id: uuid.UUID
    position: int
    part_of_speech: str | None
    meaning_vi: str | None
    definition_en: str | None
    cefr_level: CefrLevel | None
    difficulty_level: DifficultyLevel | None
    example_en: str | None
    example_vi: str | None
    pronunciations: list[PronunciationOut]
    relations: list[RelationOut]
    collocations: list[CollocationOut]
    sources: list[SourceOut]


# --------------------------------------------------------------------------- topics
class TopicCreate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("name must not be blank")
        return v


class TopicOut(_ORM):
    id: uuid.UUID
    name: str
    is_system: bool = False


class SetTopicsIn(BaseModel):
    topic_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)


class FavoriteIn(BaseModel):
    is_favorite: bool


# --------------------------------------------------------------------------- vocabulary
class VocabularyCreate(BaseModel):
    word: Annotated[str, Field(min_length=1, max_length=255)]
    source: OptText = None
    notes: OptText = None
    is_favorite: bool = False
    senses: list[SenseIn] = Field(default_factory=list, max_length=30)
    topic_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    collection_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)

    @field_validator("word")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("word must not be blank")
        return v


class VocabularyUpdate(BaseModel):
    """PATCH semantics: omitted = unchanged; explicit null clears `source` / `notes`.
    `senses`, when sent, is the complete new list (matched to existing senses by `id`)."""

    model_config = ConfigDict(extra="forbid")

    word: Annotated[str | None, Field(min_length=1, max_length=255)] = None
    source: OptText = None
    notes: OptText = None
    is_favorite: bool | None = None
    senses: list[SenseIn] | None = Field(default=None, max_length=30)

    @field_validator("word")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = " ".join(v.split())
        if not v:
            raise ValueError("word must not be blank")
        return v


class VocabularyOut(_ORM):
    id: uuid.UUID
    word: str
    source: str | None
    notes: str | None
    is_favorite: bool
    created_at: datetime
    updated_at: datetime
    senses: list[SenseOut]
    topics: list[TopicOut] = Field(default_factory=list)
    # Not ORM attributes: filled in by the service.
    status: LearningStatus = "New"
    next_review_at: datetime | None = None
    collection_ids: list[uuid.UUID] = Field(default_factory=list)


class VocabularyListItem(BaseModel):
    id: uuid.UUID
    word: str
    is_favorite: bool
    status: LearningStatus
    parts_of_speech: list[str]
    meaning_vi: str | None  # first non-empty meaning, for list display
    cefr_level: CefrLevel | None  # lowest-level (easiest) CEFR among senses
    difficulty_level: DifficultyLevel | None  # hardest among senses
    topics: list[TopicOut]
    created_at: datetime


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int