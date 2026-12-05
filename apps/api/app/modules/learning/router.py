"""API học từ mới (SDD mục 6.4)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.modules.learning import service
from app.modules.learning.schemas import (
    LearningSessionOut, RecordIn, RecordOut, SessionStartIn, SessionSummaryOut, TodayOut,
)
from app.modules.learning.service import DomainError, to_http

router = APIRouter(prefix="/learning", tags=["learning"])


def _run(fn, *args):
    try:
        return fn(*args)
    except DomainError as exc:
        raise to_http(exc) from exc


@router.get("/today", response_model=TodayOut)
def today(db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Mục tiêu hôm nay, số từ mới còn lại và phiên đang mở (nếu có)."""
    return service.today_overview(db, user)


@router.post("/sessions", response_model=LearningSessionOut, status_code=201)
def start_session(body: SessionStartIn | None = None, db: Session = Depends(get_db),
                  user=Depends(get_current_user)):
    """Bắt đầu phiên học từ mới; nếu hôm nay còn phiên đang mở thì tiếp tục phiên đó."""
    return _run(service.start_session, db, user, body)


@router.get("/sessions/{session_id}", response_model=LearningSessionOut)
def get_session(session_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _run(service.get_session, db, user, session_id)


@router.post("/sessions/{session_id}/records", response_model=RecordOut)
def submit_record(session_id: UUID, body: RecordIn, db: Session = Depends(get_db),
                  user=Depends(get_current_user)):
    """Ghi nhận kết quả từng câu hỏi. Idempotent theo `client_request_id`."""
    return _run(service.submit_record, db, user, session_id, body)


@router.post("/sessions/{session_id}/complete", response_model=SessionSummaryOut)
def complete_session(session_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _run(service.complete_session, db, user, session_id)