"""Máy trạng thái của từ: New / Learning / Review / Mastered / Archived (FR-018).

Nguyên tắc:
- Trạng thái được SUY RA từ lịch sử học (FSRS state, reps, stability, chuỗi đúng...),
  không đặt tay. Người dùng chỉ được Archive / Unarchive thủ công.
- BR-009: Mastered phải dựa trên lịch sử ghi nhớ, không thể đánh dấu thủ công.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.modules.learning.models import VocabStatus
from app.modules.review.fsrs_scheduler import State

# Ngưỡng Mastered (có thể chuyển sang cấu hình)
MASTERED_MIN_STABILITY_DAYS = 21.0
MASTERED_MIN_REPS = 5
MASTERED_MIN_CONSECUTIVE_CORRECT = 3
MASTERED_MAX_LAPSE_RATE = 0.34  # lapses / reps


class InvalidTransition(Exception):
    pass


@dataclass(frozen=True)
class ProgressSnapshot:
    status: VocabStatus
    fsrs_state: int
    reps: int
    lapses: int
    stability: float
    consecutive_correct: int
    due_at: datetime | None


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def snapshot(p: Any) -> ProgressSnapshot:
    return ProgressSnapshot(
        status=p.status,
        fsrs_state=int(p.fsrs_state or 0),
        reps=int(p.reps or 0),
        lapses=int(p.lapses or 0),
        stability=float(p.stability or 0.0),
        consecutive_correct=int(p.consecutive_correct or 0),
        due_at=_utc(p.due_at),
    )


def is_mastered(s: ProgressSnapshot) -> bool:
    if s.fsrs_state != int(State.REVIEW) or s.reps < MASTERED_MIN_REPS:
        return False
    if s.stability < MASTERED_MIN_STABILITY_DAYS:
        return False
    if s.consecutive_correct < MASTERED_MIN_CONSECUTIVE_CORRECT:
        return False
    return (s.lapses / s.reps) <= MASTERED_MAX_LAPSE_RATE


def derive_status(s: ProgressSnapshot, now: datetime, *, ignore_archived: bool = False) -> VocabStatus:
    if s.status == VocabStatus.ARCHIVED and not ignore_archived:
        return VocabStatus.ARCHIVED
    if s.reps == 0 or s.fsrs_state == int(State.NEW):
        return VocabStatus.NEW
    if s.fsrs_state in (int(State.LEARNING), int(State.RELEARNING)):
        return VocabStatus.LEARNING
    # fsrs_state == REVIEW
    if s.due_at is not None and s.due_at <= now:
        return VocabStatus.REVIEW          # đến hạn ôn (kể cả từ từng Mastered)
    return VocabStatus.MASTERED if is_mastered(s) else VocabStatus.LEARNING


def refresh_status(p: Any, now: datetime | None = None) -> tuple[VocabStatus, VocabStatus]:
    """Tính lại và gán `p.status`. Trả (cũ, mới)."""
    now = _utc(now) or datetime.now(timezone.utc)
    old = p.status
    new = derive_status(snapshot(p), now)
    p.status = new
    return old, new


def archive(p: Any) -> None:
    p.status = VocabStatus.ARCHIVED


def unarchive(p: Any, now: datetime | None = None) -> VocabStatus:
    if p.status != VocabStatus.ARCHIVED:
        raise InvalidTransition("Từ này chưa bị lưu trữ")
    now = _utc(now) or datetime.now(timezone.utc)
    p.status = derive_status(snapshot(p), now, ignore_archived=True)
    return p.status


def request_manual_change(p: Any, target: VocabStatus, now: datetime | None = None) -> VocabStatus:
    """Chỉ cho phép chuyển thủ công sang/ra khỏi Archived."""
    if target == VocabStatus.ARCHIVED:
        if p.status == VocabStatus.ARCHIVED:
            raise InvalidTransition("Từ đã ở trạng thái Archived")
        archive(p)
        return p.status
    if p.status == VocabStatus.ARCHIVED:
        new = unarchive(p, now)
        if new != target:
            raise InvalidTransition(f"Sau khi bỏ lưu trữ, trạng thái đúng là {new.value}, không phải {target.value}")
        return new
    raise InvalidTransition(
        "Trạng thái được cập nhật tự động từ lịch sử học và kết quả kiểm tra (BR-009); "
        "chỉ có thể lưu trữ hoặc bỏ lưu trữ thủ công."
    )