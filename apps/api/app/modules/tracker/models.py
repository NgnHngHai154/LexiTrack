"""ORM cho Learning Tracker, Streak, Achievement."""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class DailyActivity(Base):
    """Bảng tổng hợp theo ngày. Có thể dựng lại từ study_records + daily_new_word_credits
    (xem statistics.service.reconcile_daily_activity)."""
    __tablename__ = "daily_activities"
    __table_args__ = (UniqueConstraint("user_id", "activity_date", name="uq_activity_user_date"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    activity_date: Mapped[date] = mapped_column(Date)  # ngày theo múi giờ người dùng (BR-011)

    # Mục tiêu được chụp lại lúc tạo bản ghi của ngày: đổi mục tiêu chỉ có hiệu lực từ ngày kế tiếp
    goal_target: Mapped[int] = mapped_column(Integer, default=5, server_default="5")

    new_words_completed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    reviews_completed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # số TỪ đã ôn
    total_answers: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    correct_answers: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    study_seconds: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    goal_completed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    goal_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class UserStreak(Base):
    __tablename__ = "user_streaks"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    current_streak: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    longest_streak: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_completed_date: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class UserAchievement(Base):
    """Chỉ lưu thành tựu đã mở khoá; danh mục thành tựu nằm trong achievements.py."""
    __tablename__ = "user_achievements"
    __table_args__ = (UniqueConstraint("user_id", "code", name="uq_user_achievement"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(48))
    unlocked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    context: Mapped[dict | None] = mapped_column(JSONB)