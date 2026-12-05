"""Pydantic schemas cho học từ mới. `AnswerIn`, `WordCardOut`, `QuizQuestionOut` được module review dùng lại."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.modules.learning.models import QuizType, SessionStatus, VocabStatus
from app.modules.learning.quiz_generator import InputKind, QuizQuestion, WordContent
from app.modules.tracker.schemas import AchievementOut, DailyGoalStatus


class WordCardOut(BaseModel):
    vocabulary_id: UUID
    sense_id: UUID | None = None
    word: str
    part_of_speech: str | None = None
    meaning_vi: str | None = None
    definition_en: str | None = None
    example_en: str | None = None
    example_vi: str | None = None
    audio_url: str | None = None
    ipa_uk: str | None = None
    ipa_us: str | None = None
    cefr_level: str | None = None
    status: VocabStatus | None = None

    @classmethod
    def from_content(cls, c: WordContent, status: VocabStatus | None = None) -> "WordCardOut":
        return cls(**c.__dict__, status=status)


class QuizQuestionOut(BaseModel):
    """Câu hỏi gửi cho client; KHÔNG chứa đáp án đúng."""
    quiz_type: QuizType
    vocabulary_id: UUID
    sense_id: UUID | None = None
    input_kind: InputKind
    prompt: str
    stimulus: str | None = None
    options: list[str] = Field(default_factory=list)
    audio_url: str | None = None
    hint: str | None = None

    @classmethod
    def from_question(cls, q: QuizQuestion) -> "QuizQuestionOut":
        return cls(**q.__dict__)


class AnswerIn(BaseModel):
    """Một câu trả lời. `client_request_id` giúp gửi lại không bị ghi trùng (idempotent)."""
    client_request_id: str = Field(min_length=8, max_length=64)
    vocabulary_id: UUID
    sense_id: UUID | None = None
    quiz_type: QuizType
    answer: str | None = Field(None, max_length=500)       # bắt buộc trừ flashcard
    rating: int | None = Field(None, ge=1, le=4)           # 1 Again, 2 Hard, 3 Good, 4 Easy
    response_time_ms: int = Field(0, ge=0, le=600_000)

    @model_validator(mode="after")
    def _check(self) -> "AnswerIn":
        if self.quiz_type == QuizType.FLASHCARD:
            if self.rating is None:
                raise ValueError("Flashcard cần rating (1-4)")
        elif self.answer is None or not self.answer.strip():
            raise ValueError("Thiếu đáp án")
        return self


RecordIn = AnswerIn


class SessionStartIn(BaseModel):
    limit: int | None = Field(None, ge=1, le=50)  # mặc định: số từ còn thiếu của mục tiêu ngày
    collection_id: UUID | None = None


class LearningItemOut(BaseModel):
    card: WordCardOut
    questions: list[QuizQuestionOut]   # bước 1 nhận diện, bước 2 sản xuất; câu đầu quyết định lịch FSRS
    credited: bool = False             # từ đã được tính vào mục tiêu hôm nay


class LearningSessionOut(BaseModel):
    session_id: UUID
    status: SessionStatus
    resumed: bool = False
    started_at: datetime
    goal: DailyGoalStatus
    items: list[LearningItemOut]


class TodayOut(BaseModel):
    goal: DailyGoalStatus
    new_words_available: int
    open_session_id: UUID | None = None


class RecordOut(BaseModel):
    record_id: UUID
    duplicate: bool = False
    is_correct: bool
    correct_answer: str | None = None   # None khi trả lại kết quả của request trùng
    rating: int
    credited_new_word: bool
    status: VocabStatus
    next_due_at: datetime | None
    goal: DailyGoalStatus
    streak_current: int | None = None   # chỉ có khi vừa hoàn thành mục tiêu ngày
    newly_unlocked: list[AchievementOut] = Field(default_factory=list)


class SessionSummaryOut(BaseModel):
    session_id: UUID
    status: SessionStatus
    total_answers: int
    correct_answers: int
    accuracy: float | None
    new_words_credited: int
    goal: DailyGoalStatus