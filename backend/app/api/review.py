from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from ..api.deps import CurrentUser, Db
from ..models import Progress, Vocabulary
from ..schemas import VocabularyOut, ReviewIn

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/due", response_model=list[VocabularyOut])
def due_words(user: CurrentUser, db: Db):
    now = datetime.now(timezone.utc)
    stmt = select(Vocabulary).join(Progress, Progress.vocabulary_id == Vocabulary.id).where(Vocabulary.user_id == user.id, (Progress.next_review_at.is_(None)) | (Progress.next_review_at <= now)).order_by(Progress.next_review_at)
    return list(db.scalars(stmt))


@router.post("/submit")
def submit_review(payload: ReviewIn, user: CurrentUser, db: Db):
    progress = db.scalar(select(Progress).join(Vocabulary).where(Progress.vocabulary_id == payload.vocabulary_id, Vocabulary.user_id == user.id))
    if not progress:
        raise HTTPException(404, "Review card not found")
    intervals = {"Again": 10, "Hard": 24 * 60, "Good": 4 * 24 * 60, "Easy": 10 * 24 * 60}
    progress.status = "Learning" if payload.rating in {"Again", "Hard"} else "Review"
    progress.repetitions += 1
    if payload.rating == "Again":
        progress.lapses += 1
    progress.next_review_at = datetime.now(timezone.utc) + timedelta(minutes=intervals[payload.rating])
    progress.last_reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return {"vocabulary_id": payload.vocabulary_id, "rating": payload.rating, "next_review_at": progress.next_review_at}

