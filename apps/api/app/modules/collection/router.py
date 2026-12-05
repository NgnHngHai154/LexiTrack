import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.modules.auth.models import User
from app.modules.collection.schemas import (
    AddToCollectionsIn,
    AddWordsResult,
    CollectionCreate,
    CollectionOut,
    CollectionUpdate,
    MoveWordsIn,
    MoveWordsResult,
    VocabularyCollectionsOut,
    WordIdsIn,
)
from app.modules.collection.service import CollectionService

# No router-level prefix: this module also owns POST /vocabularies/{id}/collections.
router = APIRouter(tags=["collections"])


def get_service(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> CollectionService:
    return CollectionService(db, user)


@router.get("/collections", response_model=list[CollectionOut])
def list_collections(service: CollectionService = Depends(get_service)):
    return service.list_collections()


@router.post("/collections", response_model=CollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(data: CollectionCreate, service: CollectionService = Depends(get_service)):
    return service.create(data)


@router.get("/collections/{collection_id}", response_model=CollectionOut)
def get_collection(collection_id: uuid.UUID, service: CollectionService = Depends(get_service)):
    return service.get(collection_id)


@router.patch("/collections/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: uuid.UUID,
    data: CollectionUpdate,
    service: CollectionService = Depends(get_service),
):
    return service.update(collection_id, data)


@router.delete("/collections/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(collection_id: uuid.UUID, service: CollectionService = Depends(get_service)):
    service.delete(collection_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/collections/{collection_id}/words", response_model=AddWordsResult)
def add_words(
    collection_id: uuid.UUID, data: WordIdsIn, service: CollectionService = Depends(get_service)
):
    return service.add_words(collection_id, data.vocabulary_ids)


@router.post("/collections/{collection_id}/words/move", response_model=MoveWordsResult)
def move_words(
    collection_id: uuid.UUID, data: MoveWordsIn, service: CollectionService = Depends(get_service)
):
    return service.move_words(collection_id, data.vocabulary_ids, data.target_collection_id)


@router.delete(
    "/collections/{collection_id}/words/{word_id}", status_code=status.HTTP_204_NO_CONTENT
)
def remove_word(
    collection_id: uuid.UUID, word_id: uuid.UUID, service: CollectionService = Depends(get_service)
):
    service.remove_word(collection_id, word_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/vocabularies/{vocabulary_id}/collections", response_model=VocabularyCollectionsOut)
def add_vocabulary_to_collections(
    vocabulary_id: uuid.UUID,
    data: AddToCollectionsIn,
    service: CollectionService = Depends(get_service),
):
    return service.add_vocabulary_to_collections(vocabulary_id, data.collection_ids)