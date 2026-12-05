import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.modules.auth.models import User
from app.modules.dictionary.schemas import SearchResponse, SourceInfo
from app.modules.dictionary.service import DictionaryService, build_dictionary_service

router = APIRouter(prefix="/dictionary", tags=["dictionary"])

_service: DictionaryService | None = None


def get_dictionary_service() -> DictionaryService:
    """Process-wide singleton (shares one HTTP client and cache). Call
    `close_dictionary_service()` from the app's shutdown hook."""
    global _service
    if _service is None:
        _service = build_dictionary_service()
    return _service


async def close_dictionary_service() -> None:
    global _service
    if _service is not None:
        await _service.close()
        _service = None


def authenticated_user_id(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> uuid.UUID:
    """Authenticates, then releases the DB connection before the slow upstream calls so a
    request waiting on a dictionary provider does not hold a pooled connection."""
    user_id = user.id
    db.close()
    return user_id


@router.get("/search", response_model=SearchResponse)
async def search(
    q: str = Query(..., min_length=1, max_length=100, description="English word or phrase"),
    sources: str | None = Query(
        None,
        description="Comma-separated sources, e.g. 'oxford,google'. Omit for all default sources.",
    ),
    _user_id: uuid.UUID = Depends(authenticated_user_id),
    service: DictionaryService = Depends(get_dictionary_service),
):
    requested = [s for s in sources.split(",")] if sources else None
    return await service.search(q, requested)


@router.get("/sources", response_model=list[SourceInfo])
async def list_sources(
    _user_id: uuid.UUID = Depends(authenticated_user_id),
    service: DictionaryService = Depends(get_dictionary_service),
):
    return service.sources()