from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from ..api.deps import CurrentUser, Db
from ..models import Progress, Vocabulary
from ..schemas import VocabularyIn, VocabularyOut

router = APIRouter(prefix="/vocabularies", tags=["vocabulary"])


@router.get("", response_model=list[VocabularyOut])
def list_vocabularies(user: CurrentUser, db: Db, q: str | None = Query(default=None), status: str | None = None):
    stmt = select(Vocabulary).where(Vocabulary.user_id == user.id).order_by(Vocabulary.created_at.desc())
    if q:
        stmt = stmt.where(Vocabulary.word.ilike(f"%{q.strip()}%"))
    items = list(db.scalars(stmt))
    if status:
        ids = {p.vocabulary_id for p in db.scalars(select(Progress).where(Progress.status == status))}
        items = [v for v in items if v.id in ids]
    return items


@router.post("", response_model=VocabularyOut, status_code=201)
def create_vocabulary(payload: VocabularyIn, user: CurrentUser, db: Db):
    exists = db.scalar(select(Vocabulary).where(Vocabulary.user_id == user.id, Vocabulary.word == payload.word.strip().lower()))
    if exists:
        raise HTTPException(409, "Word already exists in your vocabulary")
    item = Vocabulary(user_id=user.id, **payload.model_dump())
    item.word = item.word.strip().lower()
    db.add(item)
    db.flush()
    db.add(Progress(user_id=user.id, vocabulary_id=item.id))
    db.commit()
    db.refresh(item)
    return item


@router.get("/{vocabulary_id}", response_model=VocabularyOut)
def get_vocabulary(vocabulary_id: str, user: CurrentUser, db: Db):
    item = db.scalar(select(Vocabulary).where(Vocabulary.id == vocabulary_id, Vocabulary.user_id == user.id))
    if not item:
        raise HTTPException(404, "Vocabulary not found")
    return item


@router.delete("/{vocabulary_id}", status_code=204)
def delete_vocabulary(vocabulary_id: str, user: CurrentUser, db: Db):
    item = db.scalar(select(Vocabulary).where(Vocabulary.id == vocabulary_id, Vocabulary.user_id == user.id))
    if not item:
        raise HTTPException(404, "Vocabulary not found")
    db.delete(item)
    db.commit()

