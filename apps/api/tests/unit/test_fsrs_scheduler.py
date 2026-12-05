from datetime import datetime, timedelta, timezone

from app.modules.review.fsrs_scheduler import CardState, FSRSScheduler, Rating, State


def test_again_is_scheduled_before_other_ratings():
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)
    scheduler = FSRSScheduler()
    previews = scheduler.preview(CardState(), now)

    assert previews[Rating.AGAIN].due == now + timedelta(minutes=10)
    assert previews[Rating.AGAIN].state == State.LEARNING
    assert previews[Rating.HARD].due < previews[Rating.GOOD].due
    assert previews[Rating.GOOD].due < previews[Rating.EASY].due


def test_review_again_increments_lapses_and_retrains():
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)
    card = CardState(
        state=State.REVIEW,
        stability=20,
        difficulty=5,
        last_review=now - timedelta(days=10),
        reps=4,
        lapses=1,
    )

    updated = FSRSScheduler().review(card, Rating.AGAIN, now)

    assert updated.state == State.RELEARNING
    assert updated.reps == 5
    assert updated.lapses == 2
    assert updated.due == now + timedelta(minutes=10)
