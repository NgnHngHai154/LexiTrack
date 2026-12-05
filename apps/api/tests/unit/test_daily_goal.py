from datetime import date
from types import SimpleNamespace

from app.modules.tracker.streak import calculate_daily_goal


def test_daily_goal_uses_snapshotted_target_and_caps_remaining():
    status = calculate_daily_goal(
        SimpleNamespace(activity_date=date(2026, 12, 5), goal_target=5, new_words_completed=7)
    )

    assert status.target == 5
    assert status.completed == 7
    assert status.remaining == 0
    assert status.percent == 100
    assert status.is_completed
    assert status.exceeded


def test_daily_goal_reports_partial_progress():
    status = calculate_daily_goal(
        SimpleNamespace(activity_date=date(2026, 12, 5), goal_target=4, new_words_completed=1)
    )

    assert status.remaining == 3
    assert status.percent == 25
    assert not status.is_completed
    assert not status.exceeded