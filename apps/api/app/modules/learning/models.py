"""ORM cho học & ôn tập (SDD v1.1 mục 3.6, 3.7, 3.8).

Giả định có sẵn: `core.database.Base`, bảng `users`, `vocabularies` (có UNIQUE (id, user_id)),
`vocabulary_senses`.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.vocabulary.models import Vocabulary


class VocabStatus(str, enum.Enum):
    NEW = "New"
    LEARNING = "Learning"
    REVIEW = "Review"
    MASTERED = "Mastered"
    ARCHIVED = "Archived"


class QuizType(str, enum.Enum):
    WORD_TO_MEANING = "word_to_meaning"
    MEANING_TO_WORD = "meaning_to_word"
    MULTIPLE_CHOICE = "multiple_choice"
    FILL_BLANK = "fill_blank"
    COMPLETE_SENTENCE = "complete_sentence"
    LISTEN_CHOOSE = "listen_choose"
    TYPE_WORD = "type_word"
    FLASHCARD = "flashcard"


class SessionType(str, enum.Enum):
    LEARN = "learn"
    REVIEW = "review"


class SessionStatus(str, enum.Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class RecordKind(str, enum.Enum):
    LEARN = "learn"
    REVIEW = "review"


def _enum(cls: type[enum.Enum], name: str) -> SAEnum:
    # Lưu dạng VARCHAR (không dùng native enum) để migration đơn giản.
    return SAEnum(
        cls,
        name=name,
        native_enum=False,
        length=24,
        validate_strings=True,
        values_callable=lambda e: [m.value for m in e],
    )


class LearningSession(Base):
    """Phiên học từ mới (learn) hoặc phiên ôn tập (review)."""

    __tablename__ = "learning_sessions"
    __table_args__ = (Index("ix_learning_sessions_user_date", "user_id", "activity_date"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    session_type: Mapped[SessionType] = mapped_column(_enum(SessionType, "session_type"))
    status: Mapped[SessionStatus] = mapped_column(
        _enum(SessionStatus, "session_status"), default=SessionStatus.IN_PROGRESS
    )
    activity_date: Mapped[date] = mapped_column(Date)  # ngày theo múi giờ người dùng
    vocabulary_ids: Mapped[list[str]] = mapped_column(JSONB, default=list)  # UUIDs as strings
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserVocabularyProgress(Base):
    """Tiến độ học + trạng thái FSRS. Một từ = một lịch ôn (quyết định thiết kế v1.1, mục 15)."""

    __tablename__ = "user_vocabulary_progress"
    __table_args__ = (
        # Composite FK: user_id của tiến độ luôn trùng chủ sở hữu của từ (SDD 3.6)
        ForeignKeyConstraint(
            ["vocabulary_id", "user_id"],
            ["vocabularies.id", "vocabularies.user_id"],
            name="fk_progress_vocab_owner",
            ondelete="CASCADE",
        ),
        UniqueConstraint("user_id", "vocabulary_id", name="uq_progress_user_vocabulary"),
        Index("ix_progress_user_status", "user_id", "status"),
        Index("ix_progress_user_due", "user_id", "due_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    vocabulary_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid)

    status: Mapped[VocabStatus] = mapped_column(
        _enum(VocabStatus, "vocab_status"),
        default=VocabStatus.NEW,
        server_default=VocabStatus.NEW.value,
    )

    # --- FSRS ---
    fsrs_state: Mapped[int] = mapped_column(
        SmallInteger, default=0, server_default="0"
    )  # State enum
    stability: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    difficulty: Mapped[float] = mapped_column(
        Float, default=0.0, server_default="0"
    )  # Difficulty của FSRS
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scheduled_days: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    reps: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    lapses: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    # --- thống kê ghi nhớ ---
    correct_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    wrong_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    consecutive_correct: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    # Phiên học đầu tiên chạm vào từ: căn cứ "status = New trước phiên học" của BR-012
    first_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("learning_sessions.id")
    )
    first_learned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    vocabulary: Mapped["Vocabulary"] = relationship(back_populates="progress")

    @property
    def next_review_at(self) -> datetime | None:
        return self.due_at

    @next_review_at.setter
    def next_review_at(self, value: datetime | None) -> None:
        self.due_at = value


class StudyRecord(Base):
    """Lịch sử từng câu trả lời; nguồn sự thật để dựng lại thống kê (BR-010)."""

    __tablename__ = "study_records"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "client_request_id", name="uq_study_record_request"
        ),  # idempotent
        Index("ix_study_records_user_date", "user_id", "activity_date"),
        Index("ix_study_records_user_vocab", "user_id", "vocabulary_id", "answered_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    vocabulary_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("vocabularies.id", ondelete="CASCADE")
    )
    sense_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("vocabulary_senses.id", ondelete="SET NULL")
    )
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("learning_sessions.id", ondelete="SET NULL")
    )

    record_kind: Mapped[RecordKind] = mapped_column(_enum(RecordKind, "record_kind"))
    quiz_type: Mapped[QuizType] = mapped_column(_enum(QuizType, "quiz_type"))
    is_correct: Mapped[bool] = mapped_column(Boolean)
    rating: Mapped[int] = mapped_column(SmallInteger)  # 1..4
    response_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    is_new_word: Mapped[bool] = mapped_column(Boolean, default=False)  # lần học đầu tiên của từ
    client_request_id: Mapped[str] = mapped_column(String(64))

    activity_date: Mapped[date] = mapped_column(Date)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class DailyNewWordCredit(Base):
    """Chống tính trùng từ mới vào mục tiêu ngày ở mức DB (BR-008, BR-010, BR-012)."""

    __tablename__ = "daily_new_word_credits"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "activity_date", "vocabulary_id", name="uq_credit_user_date_vocab"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    activity_date: Mapped[date] = mapped_column(Date)
    vocabulary_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("vocabularies.id", ondelete="CASCADE")
    )
    study_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("study_records.id", ondelete="CASCADE")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
