import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.modules.auth.models import User
from app.modules.vocabulary.schemas import (
    FavoriteIn,
    Page,
    SetTopicsIn,
    TopicCreate,
    TopicOut,
    VocabularyCreate,
    VocabularyListItem,
    VocabularyOut,
    VocabularyUpdate,
)
from app.modules.vocabulary.service import VocabularyFilters, VocabularyService

router = APIRouter(prefix="/vocabularies", tags=["vocabulary"])
topics_router = APIRouter(prefix="/topics", tags=["vocabulary"])


def get_service(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> VocabularyService:
    return VocabularyService(db, user)


@router.get("", response_model=Page[VocabularyListItem])
def list_vocabularies(
    q: str | None = Query(None, max_length=100, description="Matches the word or a Vietnamese meaning"),
    cefr: str | None = Query(None, description="A1..C2"),
    pos: str | None = Query(None, max_length=50),
    difficulty_level: str | None = Query(None, pattern="^(easy|medium|hard)$"),
    status_: str | None = Query(
        None, alias="status", pattern="^(New|Learning|Review|Mastered|Archived)$"
    ),
    topic_id: uuid.UUID | None = None,
    collection_id: uuid.UUID | None = None,
    is_favorite: bool | None = None,
    sort: str = Query("-created_at", description="created_at, word, difficulty; prefix '-' for desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    service: VocabularyService = Depends(get_service),
):
    return service.list_vocabularies(
        VocabularyFilters(
            q=q,
            cefr=cefr,
            pos=pos,
            difficulty_level=difficulty_level,
            status=status_,
            topic_id=topic_id,
            collection_id=collection_id,
            is_favorite=is_favorite,
            sort=sort,
            page=page,
            page_size=page_size,
        )
    )


@router.post("", response_model=VocabularyOut, status_code=status.HTTP_201_CREATED)
def create_vocabulary(data: VocabularyCreate, service: VocabularyService = Depends(get_service)):
    return service.create(data)


@router.get("/{vocabulary_id}", response_model=VocabularyOut)
def get_vocabulary(vocabulary_id: uuid.UUID, service: VocabularyService = Depends(get_service)):
    return service.get(vocabulary_id)


@router.patch("/{vocabulary_id}", response_model=VocabularyOut)
def update_vocabulary(
    vocabulary_id: uuid.UUID,
    data: VocabularyUpdate,
    service: VocabularyService = Depends(get_service),
):
    return service.update(vocabulary_id, data)


@router.delete("/{vocabulary_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vocabulary(vocabulary_id: uuid.UUID, service: VocabularyService = Depends(get_service)):
    service.delete(vocabulary_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{vocabulary_id}/favorite", response_model=VocabularyOut)
def set_favorite(
    vocabulary_id: uuid.UUID, data: FavoriteIn, service: VocabularyService = Depends(get_service)
):
    return service.set_favorite(vocabulary_id, data.is_favorite)


@router.put("/{vocabulary_id}/topics", response_model=VocabularyOut)
def set_topics(
    vocabulary_id: uuid.UUID, data: SetTopicsIn, service: VocabularyService = Depends(get_service)
):
    return service.set_topics(vocabulary_id, data.topic_ids)


@topics_router.get("", response_model=list[TopicOut])
def list_topics(service: VocabularyService = Depends(get_service)):
    return service.list_topics()


@topics_router.post("", response_model=TopicOut, status_code=status.HTTP_201_CREATED)
def create_topic(data: TopicCreate, service: VocabularyService = Depends(get_service)):
    return service.create_topic(data)