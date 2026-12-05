from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.modules.learning.models import VocabStatus
from app.modules.learning.state_machine import derive_status, refresh_status
from app.modules.review.fsrs_scheduler import State


def progress(**overrides):
    values = {
        "status": VocabStatus.NEW,
        "fsrs_state": int(State.NEW),
        "reps": 0,
        "lapses": 0,
        "stability": 0.0,
        "consecutive_correct": 0,
        "due_at": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_new_word_becomes_learning_after_first_review():
    state = progress(fsrs_state=int(State.LEARNING), reps=1, stability=2.0)

    assert derive_status(state, datetime.now(timezone.utc)) == VocabStatus.LEARNING


def test_due_review_state_takes_priority_over_mastered():
    state = progress(
        status=VocabStatus.MASTERED,
        fsrs_state=int(State.REVIEW),
        reps=8,
        stability=30,
        consecutive_correct=5,
        due_at=datetime.now(timezone.utc) - timedelta(seconds=1),
    )

    assert derive_status(state, datetime.now(timezone.utc)) == VocabStatus.REVIEW


def test_mastered_requires_a_stable_history():
    now = datetime.now(timezone.utc)
    state = progress(
        fsrs_state=int(State.REVIEW),
        reps=5,
        stability=21,
        consecutive_correct=3,
        due_at=now + timedelta(days=1),
    )

    assert refresh_status(state, now) == (VocabStatus.NEW, VocabStatus.MASTERED)
    assert state.status == VocabStatus.MASTERED