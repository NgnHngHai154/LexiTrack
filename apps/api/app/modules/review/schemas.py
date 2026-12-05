"""Pydantic schemas cho ôn tập (FR-021, FR-022)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.learning.models import SessionStatus, VocabStatus
from app.modules.learning.schemas import AnswerIn, QuizQuestionOut, WordCardOut
from app.modules.tracker.schemas import AchievementOut


class ReviewDashboardOut(BaseModel):
    due_today: int            # đến hạn tới hết hôm nay (giờ địa phương)
    overdue: int              # đã quá hạn từ trước hôm nay
    reviewed_today: int       # số từ đã ôn hôm nay
    wrong_today: int          # số từ trả lời sai hôm nay
    priority: int             # số từ đến hạn thuộc nhóm Weak/Critical cần ưu tiên


class ReviewItemOut(BaseModel):
    card: WordCardOut
    question: QuizQuestionOut
    retrievability: float                 # xác suất nhớ hiện tại
    overdue_days: float                   # 0 nếu chưa quá hạn
    next_intervals: dict[str, str]        # {"again": "10 phút", "hard": "2 ngày", ...}


class ReviewQueueOut(BaseModel):
    total_due: int
    items: list[ReviewItemOut]


class ReviewSessionOut(BaseModel):
    session_id: UUID
    status: SessionStatus
    queue: ReviewQueueOut


class ReviewSubmitIn(AnswerIn):
    session_id: UUID | None = None        # tuỳ chọn; có thì kết quả được gom vào phiên ôn


class ReviewSubmitOut(BaseModel):
    record_id: UUID
    duplicate: bool = False
    is_correct: bool
    correct_answer: str | None = None
    rating: int = Field(ge=1, le=4)
    status: VocabStatus
    due_at: datetime | None
    interval_days: int
    requeue_soon: bool                    # đến hạn lại trong < 1 giờ: client nên đưa lại cuối hàng đợi
    newly_unlocked: list[AchievementOut] = Field(default_factory=list)


class ReviewSessionSummaryOut(BaseModel):
    session_id: UUID
    status: SessionStatus
    total_answers: int
    correct_answers: int
    accuracy: float | None
    again_count: int
    perfect: bool
    newly_unlocked: list[AchievementOut] = Field(default_factory=list)