from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.modules.tracker.streak import (
    activity_level,
    effective_current_streak,
    local_date,
    local_day_bounds,
)


def test_local_date_uses_users_timezone():
    instant = datetime(2026, 12, 4, 18, 30, tzinfo=timezone.utc)

    assert local_date("Asia/Ho_Chi_Minh", instant) == date(2026, 12, 5)


def test_local_day_bounds_are_utc_and_cover_one_local_day():
    start, end = local_day_bounds("Asia/Ho_Chi_Minh", date(2026, 12, 5))

    assert start == datetime(2026, 12, 4, 17, tzinfo=timezone.utc)
    assert (end - start).total_seconds() == 24 * 60 * 60


def test_current_streak_expires_after_a_missed_day():
    streak = SimpleNamespace(current_streak=4, last_completed_date=date(2026, 12, 3))

    assert effective_current_streak(streak, date(2026, 12, 4)) == 4
    assert effective_current_streak(streak, date(2026, 12, 5)) == 0


def test_activity_level_distinguishes_empty_partial_and_completed_days():
    assert activity_level(None) == 0
    assert activity_level(SimpleNamespace(new_words_completed=1, reviews_completed=0, total_answers=1,
                                          goal_target=5, goal_completed=False)) == 1
    assert activity_level(SimpleNamespace(new_words_completed=5, reviews_completed=0, total_answers=5,
                                          goal_target=5, goal_completed=True)) == 2