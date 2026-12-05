from datetime import datetime, timedelta, timezone

from app.modules.review.fsrs_scheduler import State
from app.modules.statistics.retention import RetentionInput, RetentionTier, assess


def test_retention_score_is_bounded_and_unassessed_cards_are_not_strong():
    result = assess(
        RetentionInput(
            reps=0,
            lapses=0,
            correct_count=0,
            wrong_count=0,
            consecutive_correct=0,
            stability=0,
            difficulty=0,
            fsrs_state=int(State.NEW),
            last_reviewed_at=None,
            due_at=None,
        )
    )

    assert 0 <= result.score <= 1
    assert result.tier != RetentionTier.STRONG


def test_repeated_lapses_without_recent_success_cannot_be_strong():
    now = datetime.now(timezone.utc)
    result = assess(
        RetentionInput(
            reps=5,
            lapses=3,
            correct_count=2,
            wrong_count=3,
            consecutive_correct=0,
            stability=8,
            difficulty=8,
            fsrs_state=int(State.REVIEW),
            last_reviewed_at=now - timedelta(days=10),
            due_at=now - timedelta(days=1),
        ),
        now,
    )

    assert result.tier in (RetentionTier.WEAK, RetentionTier.CRITICAL)
    assert "Đã quá hạn ôn tập" in result.reasons