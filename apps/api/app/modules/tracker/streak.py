"""Hoạt động theo ngày, mục tiêu ngày và streak (FR-028..FR-030, BR-006, BR-011).

Quy tắc:
- Mọi "ngày" tính theo múi giờ của người dùng (`user.timezone`, IANA).
- Mục tiêu ngày được chụp (snapshot) vào `daily_activities.goal_target` lúc tạo bản ghi ngày.
- Streak chỉ tăng khi hoàn thành mục tiêu TỪ MỚI; ôn tập không làm tăng streak.
- Streak chỉ đi tới: cập nhật cho ngày <= last_completed_date là no-op, chống sửa lịch sử để gian lận.
- Mọi hàm ghi đều chạy trong transaction của caller và khoá dòng bằng SELECT ... FOR UPDATE.
"""
from __future__ import annotations

import math
import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.modules.tracker.models import DailyActivity, UserStreak
from app.modules.tracker.schemas import DailyGoalStatus

DEFAULT_DAILY_GOAL = 5
MAX_ANSWER_MS = 120_000  # tối đa 2 phút / câu khi cộng thời gian học (tránh treo tab làm phồng số liệu)


# ------------------------------------------------------------------ múi giờ
def user_zone(tz_name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def local_date(tz_name: str | None, now: datetime | None = None) -> date:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(user_zone(tz_name)).date()


def local_day_bounds(tz_name: str | None, d: date) -> tuple[datetime, datetime]:
    """[bắt đầu, kết thúc) của ngày địa phương `d`, quy ra UTC (an toàn với DST)."""
    zone = user_zone(tz_name)
    start = datetime.combine(d, time.min, tzinfo=zone).astimezone(timezone.utc)
    end = datetime.combine(d + timedelta(days=1), time.min, tzinfo=zone).astimezone(timezone.utc)
    return start, end


def _user_goal(user: Any) -> int:
    return max(1, int(getattr(user, "daily_goal", None) or DEFAULT_DAILY_GOAL))


# ------------------------------------------------------------------ hoạt động ngày
def get_or_create_activity(db: Session, user: Any, activity_date: date) -> DailyActivity:
    """Tạo (nếu chưa có) và khoá dòng hoạt động của ngày."""
    db.execute(
        pg_insert(DailyActivity)
        .values(id=uuid.uuid4(), user_id=user.id, activity_date=activity_date, goal_target=_user_goal(user))
        .on_conflict_do_nothing(index_elements=["user_id", "activity_date"])
    )
    return db.execute(
        select(DailyActivity)
        .where(DailyActivity.user_id == user.id, DailyActivity.activity_date == activity_date)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one()


def record_answer(db: Session, user: Any, activity_date: date, *, is_correct: bool,
                  response_time_ms: int, counted_review_word: bool = False) -> DailyActivity:
    """Cộng một câu trả lời vào thống kê ngày.
    `counted_review_word=True` khi đây là lần đầu từ được ôn trong ngày (đếm số TỪ đã ôn)."""
    act = get_or_create_activity(db, user, activity_date)
    act.total_answers += 1
    if is_correct:
        act.correct_answers += 1
    act.study_seconds += math.ceil(min(max(response_time_ms, 0), MAX_ANSWER_MS) / 1000)
    if counted_review_word:
        act.reviews_completed += 1
    return act


def increment_new_words(db: Session, user: Any, activity_date: date) -> DailyActivity:
    act = get_or_create_activity(db, user, activity_date)
    act.new_words_completed += 1
    return act


# ------------------------------------------------------------------ mục tiêu ngày
def calculate_daily_goal(activity: DailyActivity) -> DailyGoalStatus:
    target = max(1, activity.goal_target or DEFAULT_DAILY_GOAL)
    done = activity.new_words_completed or 0
    return DailyGoalStatus(
        activity_date=activity.activity_date,
        target=target,
        completed=done,
        remaining=max(0, target - done),
        percent=min(100, int(done * 100 / target)),
        is_completed=done >= target,
        exceeded=done > target,
    )


def get_daily_goal_status(db: Session, user: Any, activity_date: date) -> DailyGoalStatus:
    """Chỉ đọc; không tạo bản ghi nếu ngày chưa có hoạt động."""
    act = db.scalar(select(DailyActivity).where(
        DailyActivity.user_id == user.id, DailyActivity.activity_date == activity_date))
    if act is None:
        target = _user_goal(user)
        return DailyGoalStatus(activity_date=activity_date, target=target, completed=0, remaining=target,
                               percent=0, is_completed=False, exceeded=False)
    return calculate_daily_goal(act)


def activity_level(act: DailyActivity | None) -> int:
    """0 chưa học (xám) | 1 học một phần (nhạt) | 2 đạt mục tiêu | 3 vượt mục tiêu (đậm)."""
    if act is None or (act.new_words_completed == 0 and act.reviews_completed == 0 and act.total_answers == 0):
        return 0
    if act.new_words_completed > act.goal_target:
        return 3
    return 2 if act.goal_completed else 1


# ------------------------------------------------------------------ streak
def _lock_streak(db: Session, user_id: uuid.UUID) -> UserStreak:
    db.execute(pg_insert(UserStreak).values(user_id=user_id)
               .on_conflict_do_nothing(index_elements=["user_id"]))
    return db.execute(
        select(UserStreak).where(UserStreak.user_id == user_id)
        .with_for_update().execution_options(populate_existing=True)
    ).scalar_one()


def update_streak(db: Session, user_id: uuid.UUID, activity_date: date) -> UserStreak:
    """Gọi đúng một lần khi ngày `activity_date` vừa hoàn thành mục tiêu.
    Khoá dòng user_streaks (FOR UPDATE) để request đồng thời không cộng trùng (SDD mục 6)."""
    s = _lock_streak(db, user_id)
    last = s.last_completed_date

    if last is not None and activity_date <= last:
        return s  # đã tính cho ngày này (hoặc ngày cũ hơn): không cộng trùng, không sửa lịch sử
    if last is not None and activity_date == last + timedelta(days=1):
        s.current_streak += 1
    else:
        s.current_streak = 1  # lần đầu hoặc đã đứt chuỗi

    s.last_completed_date = activity_date
    s.longest_streak = max(s.longest_streak, s.current_streak)
    return s


def get_streak(db: Session, user_id: uuid.UUID) -> UserStreak | None:
    return db.get(UserStreak, user_id)


def effective_current_streak(streak: UserStreak | None, today: date) -> int:
    """Streak còn hiệu lực nếu hôm nay hoặc hôm qua đã hoàn thành; nếu không thì đã bị ngắt."""
    if streak is None or streak.last_completed_date is None:
        return 0
    return streak.current_streak if streak.last_completed_date >= today - timedelta(days=1) else 0


def build_streak_out(db: Session, user: Any, today: date) -> dict[str, Any]:
    s = get_streak(db, user.id)
    done_today = bool(s and s.last_completed_date == today)
    current = effective_current_streak(s, today)
    return {
        "current_streak": current,
        "longest_streak": s.longest_streak if s else 0,
        "last_completed_date": s.last_completed_date if s else None,
        "goal_completed_today": done_today,
        "at_risk": current > 0 and not done_today,
    }


def rebuild_streak_from_history(db: Session, user_id: uuid.UUID) -> UserStreak:
    """Dùng cho job đối soát: dựng lại streak từ các ngày `goal_completed = true`."""
    days = list(db.scalars(
        select(DailyActivity.activity_date)
        .where(DailyActivity.user_id == user_id, DailyActivity.goal_completed.is_(True))
        .order_by(DailyActivity.activity_date)
    ))
    longest = run = 0
    prev: date | None = None
    for d in days:
        run = run + 1 if prev is not None and d == prev + timedelta(days=1) else 1
        longest = max(longest, run)
        prev = d

    s = _lock_streak(db, user_id)
    s.current_streak = run if days else 0
    s.longest_streak = longest
    s.last_completed_date = prev
    return s