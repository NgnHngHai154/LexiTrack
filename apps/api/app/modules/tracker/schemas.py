"""Pydantic schemas cho tracker."""
from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class DailyGoalStatus(BaseModel):
    activity_date: date
    target: int
    completed: int
    remaining: int
    percent: int = Field(ge=0, le=100)
    is_completed: bool
    exceeded: bool


class StreakOut(BaseModel):
    current_streak: int
    longest_streak: int
    last_completed_date: date | None
    goal_completed_today: bool
    at_risk: bool  # còn streak nhưng hôm nay chưa hoàn thành mục tiêu


class AchievementOut(BaseModel):
    code: str
    title: str
    description: str
    unlocked: bool = True
    unlocked_at: datetime | None = None


class CalendarCell(BaseModel):
    date: date
    in_month: bool
    level: int = Field(ge=0, le=3)  # 0 chưa học, 1 một phần, 2 đạt mục tiêu, 3 vượt mục tiêu
    new_words: int = 0
    reviews: int = 0
    goal_target: int = 0
    goal_completed: bool = False


class CalendarMonthOut(BaseModel):
    year: int
    month: int
    week_start: str            # "mon" | "sun"
    weekday_labels: list[str]
    weeks: list[list[CalendarCell]]
    streak: StreakOut
    today_goal: DailyGoalStatus


class DayWord(BaseModel):
    vocabulary_id: UUID
    word: str


class DayDetailOut(BaseModel):
    date: date
    level: int
    goal_target: int
    goal_completed: bool
    new_words_completed: int
    reviews_completed: int
    total_answers: int
    correct_answers: int
    accuracy: float | None
    study_seconds: int
    words_learned: list[DayWord]
    words_reviewed: list[DayWord]