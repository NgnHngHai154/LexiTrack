"""API thống kê & phân tích (SDD mục 6, FR-023..FR-027)."""
from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.modules.learning.service import DomainError, to_http
from app.modules.statistics import service
from app.modules.statistics.service import (
    CollectionStatsOut, DailyStatsOut, DashboardStats, RecommendationsOut, RetentionOverviewOut,
)

router = APIRouter(prefix="/statistics", tags=["statistics"])


def _run(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except DomainError as exc:
        raise to_http(exc) from exc


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return service.get_dashboard(db, user)


@router.get("/daily", response_model=DailyStatsOut)
def daily(start: date | None = None, end: date | None = None,
          db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Thống kê theo ngày; mặc định 30 ngày gần nhất, tối đa 366 ngày."""
    return _run(service.get_daily_stats, db, user, start, end)


@router.get("/collections/{collection_id}", response_model=CollectionStatsOut)
def collection(collection_id: UUID, days: int = Query(30, ge=7, le=366),
               db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _run(service.get_collection_stats, db, user, collection_id, days)


@router.get("/retention", response_model=RetentionOverviewOut)
def retention(collection_id: UUID | None = None, weakest_limit: int = Query(20, ge=1, le=100),
              db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _run(service.get_retention_overview, db, user, collection_id, weakest_limit)


@router.get("/recommendations", response_model=RecommendationsOut)
def recommendations(limit: int = Query(10, ge=1, le=50),
                    db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _run(service.get_recommendations, db, user, limit)