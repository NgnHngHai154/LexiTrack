"""Phân tích khả năng ghi nhớ từng từ (FR-026): Strong / Medium / Weak / Critical.

Hàm thuần, không I/O. Điểm 0..1 kết hợp:
  - xác suất nhớ hiện tại theo đường quên FSRS (quá hạn -> thấp dần)   40%
  - độ chính xác lịch sử (làm mượt Laplace)                             25%
  - độ bền stability (chuẩn hoá theo 30 ngày)                           15%
  - tỷ lệ lapse (số lần quên / số lần ôn)                               10%
  - độ khó FSRS                                                         10%
rồi áp các quy tắc chặn trên cho từ hay quên.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from app.modules.review.fsrs_scheduler import DECAY, FACTOR, CardState, State, get_scheduler

STRONG_MIN = 0.75
MEDIUM_MIN = 0.55
WEAK_MIN = 0.35


class RetentionTier(str, Enum):
    STRONG = "strong"      # Ghi nhớ tốt
    MEDIUM = "medium"      # Có khả năng quên
    WEAK = "weak"          # Thường xuyên quên
    CRITICAL = "critical"  # Cần ưu tiên ôn tập


@dataclass(frozen=True)
class RetentionInput:
    reps: int
    lapses: int
    correct_count: int
    wrong_count: int
    consecutive_correct: int
    stability: float
    difficulty: float
    fsrs_state: int
    last_reviewed_at: datetime | None
    due_at: datetime | None


@dataclass(frozen=True)
class RetentionResult:
    score: float
    tier: RetentionTier
    retrievability: float
    accuracy: float
    reasons: tuple[str, ...]


def from_progress(p: Any) -> RetentionInput:
    return RetentionInput(
        reps=int(p.reps or 0), lapses=int(p.lapses or 0),
        correct_count=int(p.correct_count or 0), wrong_count=int(p.wrong_count or 0),
        consecutive_correct=int(p.consecutive_correct or 0),
        stability=float(p.stability or 0.0), difficulty=float(p.difficulty or 0.0),
        fsrs_state=int(p.fsrs_state or 0), last_reviewed_at=p.last_reviewed_at, due_at=p.due_at,
    )


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def assess(inp: RetentionInput, now: datetime | None = None) -> RetentionResult:
    now = _utc(now) or datetime.now(timezone.utc)
    card = CardState(state=State(inp.fsrs_state), stability=inp.stability, difficulty=inp.difficulty,
                     due=_utc(inp.due_at), last_review=_utc(inp.last_reviewed_at), reps=inp.reps, lapses=inp.lapses)
    r = get_scheduler().retrievability(card, now)

    answers = inp.correct_count + inp.wrong_count
    accuracy = (inp.correct_count + 1) / (answers + 2)          # Laplace: 0 dữ liệu -> 0.5
    stability_factor = min(inp.stability / 30.0, 1.0)
    lapse_rate = inp.lapses / max(inp.reps, 1)
    difficulty = inp.difficulty if inp.difficulty > 0 else 5.0
    difficulty_factor = 1.0 - (min(max(difficulty, 1.0), 10.0) - 1.0) / 9.0

    score = (0.40 * r + 0.25 * accuracy + 0.15 * stability_factor
             + 0.10 * (1.0 - min(lapse_rate, 1.0)) + 0.10 * difficulty_factor)

    reasons: list[str] = []
    if inp.due_at is not None and _utc(inp.due_at) < now and inp.fsrs_state == int(State.REVIEW):
        reasons.append("Đã quá hạn ôn tập")
    if r < 0.6:
        reasons.append("Xác suất nhớ hiện tại thấp")
    if answers >= 3 and accuracy < 0.6:
        reasons.append("Độ chính xác thấp")
    if inp.lapses >= 2:
        reasons.append(f"Đã quên {inp.lapses} lần")

    # Quy tắc chặn trên
    if inp.lapses >= 3 and inp.consecutive_correct < 2:
        score = min(score, MEDIUM_MIN - 0.01)       # không thể Strong/Medium khi hay quên
    if inp.reps >= 3 and inp.consecutive_correct == 0 and inp.wrong_count >= inp.correct_count:
        score = min(score, WEAK_MIN - 0.01)         # vừa sai và sai nhiều hơn đúng -> Critical
    if inp.fsrs_state in (int(State.LEARNING), int(State.RELEARNING)):
        score = min(score, STRONG_MIN - 0.01)       # chưa qua giai đoạn học thì chưa thể Strong

    score = max(0.0, min(1.0, score))
    tier = (RetentionTier.STRONG if score >= STRONG_MIN else RetentionTier.MEDIUM if score >= MEDIUM_MIN
            else RetentionTier.WEAK if score >= WEAK_MIN else RetentionTier.CRITICAL)
    return RetentionResult(round(score, 4), tier, round(r, 4), round(accuracy, 4), tuple(reasons))


def assess_progress(p: Any, now: datetime | None = None) -> RetentionResult:
    return assess(from_progress(p), now)


def retention_curve(stability: float, days: int = 30) -> list[tuple[int, float]]:
    """Điểm (ngày, xác suất nhớ) để vẽ đường quên của một từ."""
    if stability <= 0:
        return [(d, 0.0) for d in range(days + 1)]
    return [(d, round((1 + FACTOR * d / stability) ** DECAY, 4)) for d in range(days + 1)]