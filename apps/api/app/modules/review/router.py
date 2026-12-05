"""API ôn tập (SDD mục 6.4)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.modules.learning.service import DomainError, to_http
from app.modules.review import service
from app.modules.review.schemas import (
    ReviewDashboardOut, ReviewQueueOut, ReviewSessionOut, ReviewSessionSummaryOut,
    ReviewSubmitIn, ReviewSubmitOut,
)

router = APIRouter(prefix="/review", tags=["review"])


def _run(fn, *args):
    try:
        return fn(*args)
    except DomainError as exc:
        raise to_http(exc) from exc


@router.get("/dashboard", response_model=ReviewDashboardOut)
def dashboard(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return service.get_dashboard(db, user)


@router.get("/queue", response_model=ReviewQueueOut)
def queue(limit: int = Query(20, ge=1, le=service.MAX_QUEUE), collection_id: UUID | None = None,
          db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Hàng đợi ôn tập, ưu tiên từ có xác suất nhớ thấp nhất."""
    return _run(service.get_queue, db, user, limit, collection_id)


@router.post("/sessions", response_model=ReviewSessionOut, status_code=201)
def start_session(limit: int = Query(20, ge=1, le=service.MAX_QUEUE), collection_id: UUID | None = None,
                  db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _run(service.start_session, db, user, limit, collection_id)


@router.post("/sessions/{session_id}/complete", response_model=ReviewSessionSummaryOut)
def complete_session(session_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _run(service.complete_session, db, user, session_id)


@router.post("/submit", response_model=ReviewSubmitOut)
def submit(body: ReviewSubmitIn, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Nộp kết quả một lần ôn. Idempotent theo `client_request_id`."""
    return _run(service.submit_review, db, user, body)