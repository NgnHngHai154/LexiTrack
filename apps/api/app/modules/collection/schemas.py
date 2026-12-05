import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

HEX_COLOR = r"^#[0-9a-fA-F]{6}$"


def _blank_to_none(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


OptText = Annotated[str | None, BeforeValidator(_blank_to_none), Field(max_length=2000)]
OptColor = Annotated[str | None, BeforeValidator(_blank_to_none), Field(pattern=HEX_COLOR)]
OptIcon = Annotated[str | None, BeforeValidator(_blank_to_none), Field(max_length=50)]


def _clean_name(v: str | None) -> str | None:
    if v is None:
        return v
    v = " ".join(v.split())
    if not v:
        raise ValueError("name must not be blank")
    return v


class CollectionCreate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    description: OptText = None
    color: OptColor = None
    icon: OptIcon = None

    @field_validator("name")
    @classmethod
    def _normalize_name(cls, v: str | None) -> str | None:
        return _clean_name(v)


class CollectionUpdate(BaseModel):
    """PATCH semantics: omitted = unchanged; explicit null clears description/color/icon."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str | None, Field(min_length=1, max_length=100)] = None
    description: OptText = None
    color: OptColor = None
    icon: OptIcon = None

    @field_validator("name")
    @classmethod
    def _normalize_name(cls, v: str | None) -> str | None:
        return _clean_name(v)


class CollectionOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    color: str | None
    icon: str | None
    created_at: datetime
    word_count: int
    status_counts: dict[str, int]  # New / Learning / Review / Mastered / Archived
    mastered_count: int
    # mastered / (word_count - archived); 0.0 for an empty collection.
    progress: float


class WordIdsIn(BaseModel):
    vocabulary_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


class AddWordsResult(BaseModel):
    added: int
    already_present: int


class MoveWordsIn(BaseModel):
    vocabulary_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    target_collection_id: uuid.UUID


class MoveWordsResult(BaseModel):
    moved: int
    # Words that were not in the source collection (left untouched).
    skipped: list[uuid.UUID]


class AddToCollectionsIn(BaseModel):
    collection_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


class VocabularyCollectionsOut(BaseModel):
    vocabulary_id: uuid.UUID
    collection_ids: list[uuid.UUID]