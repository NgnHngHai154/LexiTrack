"""API Learning Tracker (SDD mục 6, FR-028..FR-031)."""
from __future__ import annotations

import calendar
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.modules.learning.models import DailyNewWordCredit, RecordKind, StudyRecord
from app.modules.tracker import achievements as ach
from app.modules.tracker import streak as trk
from app.modules.tracker.models import DailyActivity
from app.modules.tracker.schemas import (
    AchievementOut, CalendarCell, CalendarMonthOut, DailyGoalStatus, DayDetailOut, DayWord, StreakOut,
)
from app.modules.vocabulary.models import Vocabulary

router = APIRouter(prefix="/tracker", tags=["tracker"])

_LABELS_MON = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_LABELS_SUN = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


@router.get("/goal/today", response_model=DailyGoalStatus)
def goal_today(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return trk.get_daily_goal_status(db, user, trk.local_date(user.timezone))


@router.get("/streak", response_model=StreakOut)
def get_streak(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return StreakOut(**trk.build_streak_out(db, user, trk.local_date(user.timezone)))


@router.get("/calendar", response_model=CalendarMonthOut)
def get_calendar(
    year: int | None = Query(None, ge=2000, le=2100),
    month: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Lịch tháng. Lưới dựng bằng `calendar` của thư viện chuẩn, ngày bắt đầu tuần theo cấu hình người dùng."""
    today = trk.local_date(user.timezone)
    year, month = year or today.year, month or today.month

    week_start = "sun" if getattr(user, "week_start", "mon") == "sun" else "mon"
    first_weekday = calendar.SUNDAY if week_start == "sun" else calendar.MONDAY
    grid = calendar.Calendar(firstweekday=first_weekday).monthdatescalendar(year, month)

    acts = {
        a.activity_date: a
        for a in db.scalars(select(DailyActivity).where(
            DailyActivity.user_id == user.id,
            DailyActivity.activity_date >= grid[0][0],
            DailyActivity.activity_date <= grid[-1][-1]))
    }

    weeks: list[list[CalendarCell]] = []
    for week in grid:
        row = []
        for d in week:
            a = acts.get(d) if d <= today else None
            row.append(CalendarCell(
                date=d, in_month=(d.month == month), level=trk.activity_level(a),
                new_words=a.new_words_completed if a else 0,
                reviews=a.reviews_completed if a else 0,
                goal_target=a.goal_target if a else 0,
                goal_completed=bool(a and a.goal_completed),
            ))
        weeks.append(row)

    return CalendarMonthOut(
        year=year, month=month, week_start=week_start,
        weekday_labels=_LABELS_SUN if week_start == "sun" else _LABELS_MON,
        weeks=weeks,
        streak=StreakOut(**trk.build_streak_out(db, user, today)),
        today_goal=trk.get_daily_goal_status(db, user, today),
    )


@router.get("/days/{day}", response_model=DayDetailOut)
def get_day_detail(day: date, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Chi tiết một ngày khi bấm vào ô lịch."""
    act = db.scalar(select(DailyActivity).where(
        DailyActivity.user_id == user.id, DailyActivity.activity_date == day))

    learned = db.execute(
        select(Vocabulary.id, Vocabulary.word)
        .join(DailyNewWordCredit, DailyNewWordCredit.vocabulary_id == Vocabulary.id)
        .where(DailyNewWordCredit.user_id == user.id, DailyNewWordCredit.activity_date == day)
        .order_by(DailyNewWordCredit.created_at)
    ).all()
    reviewed = db.execute(
        select(Vocabulary.id, Vocabulary.word)
        .join(StudyRecord, StudyRecord.vocabulary_id == Vocabulary.id)
        .where(StudyRecord.user_id == user.id, StudyRecord.activity_date == day,
               StudyRecord.record_kind == RecordKind.REVIEW)
        .group_by(Vocabulary.id, Vocabulary.word)
        .order_by(Vocabulary.word)
        .limit(500)
    ).all()

    total = act.total_answers if act else 0
    correct = act.correct_answers if act else 0
    return DayDetailOut(
        date=day,
        level=trk.activity_level(act),
        goal_target=act.goal_target if act else 0,
        goal_completed=bool(act and act.goal_completed),
        new_words_completed=act.new_words_completed if act else 0,
        reviews_completed=act.reviews_completed if act else 0,
        total_answers=total,
        correct_answers=correct,
        accuracy=round(correct / total, 4) if total else None,
        study_seconds=act.study_seconds if act else 0,
        words_learned=[DayWord(vocabulary_id=i, word=w) for i, w in learned],
        words_reviewed=[DayWord(vocabulary_id=i, word=w) for i, w in reviewed],
    )


@router.get("/achievements", response_model=list[AchievementOut])
def get_achievements(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return ach.list_achievements(db, user.id)