import uuid
from datetime import datetime
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.utils import utcnow
from app.modules.learning.models import UserVocabularyProgress

CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
DIFFICULTY_LEVELS = ("easy", "medium", "hard")
ACCENTS = ("UK", "US")
RELATION_TYPES = ("synonym", "antonym", "word_family")
LEARNING_STATUSES = ("New", "Learning", "Review", "Mastered", "Archived")
SOURCE_TYPES = ("dictionary", "translation", "ai", "user")
VERIFICATION_STATUSES = ("unverified", "verified", "user_edited")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


# --------------------------------------------------------------------------- topics
class Topic(Base):
    """A subject tag. `user_id IS NULL` rows are system-provided topics shared by everyone."""

    __tablename__ = "topics"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_topics_user_name"),
        # NULLs never collide in a plain unique constraint, so system topics get a partial index.
        Index(
            "uq_topics_system_name",
            "name",
            unique=True,
            postgresql_where=text("user_id IS NULL"),
            sqlite_where=text("user_id IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = _created_at()

    @property
    def is_system(self) -> bool:
        return self.user_id is None


vocabulary_topics = Table(
    "vocabulary_topics",
    Base.metadata,
    Column(
        "vocabulary_id",
        Uuid,
        ForeignKey("vocabularies.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("topic_id", Uuid, ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True),
)


# --------------------------------------------------------------------------- vocabulary
class Vocabulary(Base):
    __tablename__ = "vocabularies"
    __table_args__ = (
        # Needed as the target of the composite FK from user_vocabulary_progress (SDD v1.1 §3.6).
        UniqueConstraint("id", "user_id", name="uq_vocabularies_id_user"),
        UniqueConstraint("user_id", "normalized_word", name="uq_vocabularies_user_word"),
        Index("ix_vocabularies_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    word: Mapped[str] = mapped_column(String(255))
    normalized_word: Mapped[str] = mapped_column(String(255))
    source: Mapped[str | None] = mapped_column(Text, nullable=True)  # optional reference note/URL
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=func.now()
    )

    senses: Mapped[list["VocabularySense"]] = relationship(
        back_populates="vocabulary",
        cascade="all, delete-orphan",
        order_by="VocabularySense.position",
        lazy="selectin",
    )
    topics: Mapped[list[Topic]] = relationship(secondary=vocabulary_topics, lazy="selectin")
    progress: Mapped["UserVocabularyProgress | None"] = relationship(
        back_populates="vocabulary",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )


class VocabularySense(Base):
    """One meaning / part of speech of a word (BR-004)."""

    __tablename__ = "vocabulary_senses"
    __table_args__ = (
        CheckConstraint(f"cefr_level IN ({_in(CEFR_LEVELS)})", name="cefr_valid"),
        CheckConstraint(f"difficulty_level IN ({_in(DIFFICULTY_LEVELS)})", name="difficulty_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    vocabulary_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("vocabularies.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    part_of_speech: Mapped[str | None] = mapped_column(String(50), nullable=True)
    meaning_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    definition_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    cefr_level: Mapped[str | None] = mapped_column(String(2), nullable=True)
    # Learner-facing difficulty. Not the FSRS `difficulty` float on user_vocabulary_progress.
    difficulty_level: Mapped[str | None] = mapped_column(String(10), nullable=True)
    example_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    example_vi: Mapped[str | None] = mapped_column(Text, nullable=True)

    vocabulary: Mapped[Vocabulary] = relationship(back_populates="senses")
    pronunciations: Mapped[list["VocabularyPronunciation"]] = relationship(
        back_populates="sense", cascade="all, delete-orphan", passive_deletes=True
    )
    relations: Mapped[list["VocabularyRelation"]] = relationship(
        back_populates="sense", cascade="all, delete-orphan", passive_deletes=True
    )
    collocations: Mapped[list["VocabularyCollocation"]] = relationship(
        back_populates="sense", cascade="all, delete-orphan", passive_deletes=True
    )
    sources: Mapped[list["DictionarySource"]] = relationship(
        back_populates="sense", cascade="all, delete-orphan", passive_deletes=True
    )


class VocabularyPronunciation(Base):
    __tablename__ = "vocabulary_pronunciations"
    __table_args__ = (CheckConstraint(f"accent IN ({_in(ACCENTS)})", name="accent_valid"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    sense_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("vocabulary_senses.id", ondelete="CASCADE"), index=True
    )
    # Nullable: some providers give IPA/audio without saying which accent it is, and we do not guess.
    accent: Mapped[str | None] = mapped_column(String(2), nullable=True)
    ipa: Mapped[str | None] = mapped_column(String(255), nullable=True)
    audio_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_name: Mapped[str | None] = mapped_column(String(50), nullable=True)

    sense: Mapped[VocabularySense] = relationship(back_populates="pronunciations")


class VocabularyRelation(Base):
    __tablename__ = "vocabulary_relations"
    __table_args__ = (
        CheckConstraint(f"relation_type IN ({_in(RELATION_TYPES)})", name="relation_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    sense_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("vocabulary_senses.id", ondelete="CASCADE"), index=True
    )
    relation_type: Mapped[str] = mapped_column(String(20))
    related_word: Mapped[str] = mapped_column(String(255))

    sense: Mapped[VocabularySense] = relationship(back_populates="relations")


class VocabularyCollocation(Base):
    __tablename__ = "vocabulary_collocations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    sense_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("vocabulary_senses.id", ondelete="CASCADE"), index=True
    )
    phrase: Mapped[str] = mapped_column(String(255))
    meaning: Mapped[str | None] = mapped_column(Text, nullable=True)
    example: Mapped[str | None] = mapped_column(Text, nullable=True)

    sense: Mapped[VocabularySense] = relationship(back_populates="collocations")


class DictionarySource(Base):
    """Provenance of a field on a sense (SDD v1.1 §3.5): who supplied it, whether it is AI output,
    and whether it has been verified or edited by the user."""

    __tablename__ = "dictionary_sources"
    __table_args__ = (
        CheckConstraint(f"source_type IN ({_in(SOURCE_TYPES)})", name="source_type_valid"),
        CheckConstraint(
            f"verification_status IN ({_in(VERIFICATION_STATUSES)})", name="verification_valid"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    sense_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("vocabulary_senses.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column(String(32))
    source_type: Mapped[str] = mapped_column(String(20), default="dictionary")
    field_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    verification_status: Mapped[str] = mapped_column(
        String(20), default="unverified", server_default="unverified"
    )
    fetched_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )

    sense: Mapped[VocabularySense] = relationship(back_populates="sources")

