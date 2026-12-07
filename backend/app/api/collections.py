from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from ..api.deps import CurrentUser, Db
from ..models import Collection, CollectionWord, Vocabulary
from ..schemas import CollectionIn, CollectionOut, VocabularyOut

router = APIRouter(prefix="/collections", tags=["collections"])


@router.get("", response_model=list[CollectionOut])
def list_collections(user: CurrentUser, db: Db):
    return list(db.scalars(select(Collection).where(Collection.user_id == user.id).order_by(Collection.created_at.desc())))


@router.post("", response_model=CollectionOut, status_code=201)
def create_collection(payload: CollectionIn, user: CurrentUser, db: Db):
    item = Collection(user_id=user.id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.post("/{collection_id}/words/{vocabulary_id}", status_code=204)
def add_word(collection_id: str, vocabulary_id: str, user: CurrentUser, db: Db):
    collection = db.scalar(select(Collection).where(Collection.id == collection_id, Collection.user_id == user.id))
    word = db.scalar(select(Vocabulary).where(Vocabulary.id == vocabulary_id, Vocabulary.user_id == user.id))
    if not collection or not word:
        raise HTTPException(404, "Collection or vocabulary not found")
    if not db.get(CollectionWord, (collection_id, vocabulary_id)):
        db.add(CollectionWord(collection_id=collection_id, vocabulary_id=vocabulary_id))
        db.commit()


@router.get("/{collection_id}/words", response_model=list[VocabularyOut])
def collection_words(collection_id: str, user: CurrentUser, db: Db):
    collection = db.scalar(select(Collection).where(Collection.id == collection_id, Collection.user_id == user.id))
    if not collection:
        raise HTTPException(404, "Collection not found")
    stmt = select(Vocabulary).join(CollectionWord, CollectionWord.vocabulary_id == Vocabulary.id).where(CollectionWord.collection_id == collection_id, Vocabulary.user_id == user.id)
    return list(db.scalars(stmt))

