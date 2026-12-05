"""FSRS-4.5 scheduler (thuần Python, không phụ thuộc ORM / I/O).

- Hàm thuần: nhận `CardState`, trả `CardState` mới -> dễ unit test.
- `card_from_progress` / `apply_card_to_progress` là cầu nối với bảng
  `user_vocabulary_progress` (duck typing, không import model).
- `user_vocabulary_progress.difficulty` chính là Difficulty của FSRS (1..10),
  KHÔNG phải `vocabulary_senses.difficulty_level` hiển thị cho người học.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import IntEnum
from typing import Any, Sequence


class Rating(IntEnum):
    AGAIN = 1  # Không nhớ
    HARD = 2   # Nhớ khó khăn
    GOOD = 3   # Nhớ được
    EASY = 4   # Nhớ rất tốt


class State(IntEnum):
    NEW = 0
    LEARNING = 1
    REVIEW = 2
    RELEARNING = 3


# Trọng số mặc định FSRS-4.5 (17 tham số)
DEFAULT_WEIGHTS: tuple[float, ...] = (
    0.4872, 1.4003, 3.7145, 13.8206, 5.1618, 1.2298, 0.8975, 0.031, 1.6474,
    0.1367, 1.0461, 2.1072, 0.0793, 0.3246, 1.587, 0.2272, 2.8755,
)
DECAY = -0.5
FACTOR = 19 / 81
MIN_STABILITY = 0.1
MIN_DIFFICULTY, MAX_DIFFICULTY = 1.0, 10.0


def _as_utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _opt_utc(dt: datetime | None) -> datetime | None:
    return None if dt is None else _as_utc(dt)


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


@dataclass(frozen=True)
class CardState:
    state: State = State.NEW
    stability: float = 0.0
    difficulty: float = 0.0
    due: datetime | None = None
    last_review: datetime | None = None
    reps: int = 0
    lapses: int = 0
    scheduled_days: int = 0


class FSRSScheduler:
    def __init__(
        self,
        desired_retention: float = 0.9,
        maximum_interval: int = 36500,
        again_step_minutes: int = 10,
        weights: Sequence[float] = DEFAULT_WEIGHTS,
    ) -> None:
        if not 0.7 <= desired_retention <= 0.99:
            raise ValueError("desired_retention phải nằm trong [0.7, 0.99]")
        if len(weights) != 17:
            raise ValueError("FSRS-4.5 cần đúng 17 trọng số")
        self.desired_retention = desired_retention
        self.maximum_interval = maximum_interval
        self.again_step_minutes = again_step_minutes
        self.w = tuple(weights)

    # ---------- công thức cơ bản ----------
    def elapsed_days(self, card: CardState, now: datetime | None = None) -> float:
        if card.last_review is None:
            return 0.0
        delta = _as_utc(now) - _as_utc(card.last_review)
        return max(0.0, delta.total_seconds() / 86400)

    def retrievability(self, card: CardState, now: datetime | None = None) -> float:
        """Xác suất nhớ hiện tại R(t, S)."""
        if card.state == State.NEW or card.last_review is None or card.stability <= 0:
            return 0.0
        t = self.elapsed_days(card, now)
        return (1 + FACTOR * t / card.stability) ** DECAY

    def interval_days(self, stability: float) -> int:
        raw = stability / FACTOR * (self.desired_retention ** (1 / DECAY) - 1)
        return int(max(1, min(self.maximum_interval, round(raw))))

    def _init_stability(self, rating: Rating) -> float:
        return max(MIN_STABILITY, self.w[int(rating) - 1])

    def _init_difficulty(self, rating: Rating) -> float:
        return _clamp(self.w[4] - (int(rating) - 3) * self.w[5], MIN_DIFFICULTY, MAX_DIFFICULTY)

    def _next_difficulty(self, d: float, rating: Rating) -> float:
        d = _clamp(d or 5.0, MIN_DIFFICULTY, MAX_DIFFICULTY)
        d1 = d - self.w[6] * (int(rating) - 3)
        d2 = self.w[7] * self._init_difficulty(Rating.GOOD) + (1 - self.w[7]) * d1  # mean reversion
        return _clamp(d2, MIN_DIFFICULTY, MAX_DIFFICULTY)

    def _after_recall(self, d: float, s: float, r: float, rating: Rating) -> float:
        w = self.w
        hard_penalty = w[15] if rating == Rating.HARD else 1.0
        easy_bonus = w[16] if rating == Rating.EASY else 1.0
        growth = (
            math.exp(w[8]) * (11 - d) * s ** (-w[9])
            * (math.exp((1 - r) * w[10]) - 1) * hard_penalty * easy_bonus
        )
        return max(MIN_STABILITY, s * (1 + growth))

    def _after_forget(self, d: float, s: float, r: float) -> float:
        w = self.w
        s_new = w[11] * d ** (-w[12]) * ((s + 1) ** w[13] - 1) * math.exp((1 - r) * w[14])
        return max(MIN_STABILITY, min(s_new, s))  # quên thì stability không được tăng

    def _raw(self, card: CardState, rating: Rating, now: datetime) -> tuple[float, float, int]:
        """Trả (stability, difficulty, lapses) mới, chưa tính lịch."""
        if card.state == State.NEW:
            return self._init_stability(rating), self._init_difficulty(rating), 0

        d_old = _clamp(card.difficulty or 5.0, MIN_DIFFICULTY, MAX_DIFFICULTY)
        d_new = self._next_difficulty(d_old, rating)
        s0 = max(card.stability, MIN_STABILITY)
        lapses = card.lapses

        if card.state == State.REVIEW:
            r = self.retrievability(card, now)
            if rating == Rating.AGAIN:
                s = self._after_forget(d_old, s0, r)
                lapses += 1
            else:
                s = self._after_recall(d_old, s0, r, rating)
        elif card.state == State.LEARNING:  # học trong ngày đầu
            s = s0 if rating == Rating.AGAIN else max(s0, self._init_stability(rating))
        else:  # RELEARNING: giữ stability sau lapse
            s = s0
        return s, d_new, lapses

    # ---------- API chính ----------
    def preview(self, card: CardState, now: datetime | None = None) -> dict[Rating, CardState]:
        """Kết quả của cả 4 mức đánh giá (dùng để hiển thị "Again 10 phút, Good 3 ngày...")."""
        now = _as_utc(now)
        raw = {r: self._raw(card, r, now) for r in Rating}
        reps = card.reps + 1

        s, d, lapses = raw[Rating.AGAIN]
        again_state = State.LEARNING if card.state in (State.NEW, State.LEARNING) else State.RELEARNING
        out: dict[Rating, CardState] = {
            Rating.AGAIN: CardState(
                state=again_state, stability=s, difficulty=d,
                due=now + timedelta(minutes=self.again_step_minutes),
                last_review=now, reps=reps, lapses=lapses, scheduled_days=0,
            )
        }

        hard = self.interval_days(raw[Rating.HARD][0])
        good = self.interval_days(raw[Rating.GOOD][0])
        easy = self.interval_days(raw[Rating.EASY][0])
        hard = min(hard, good)          # đảm bảo Hard <= Good < Easy
        good = max(good, hard + 1)
        easy = max(easy, good + 1)
        cap = self.maximum_interval
        days_by_rating = {Rating.HARD: min(hard, cap), Rating.GOOD: min(good, cap), Rating.EASY: min(easy, cap)}

        for rating, days in days_by_rating.items():
            s, d, lapses = raw[rating]
            out[rating] = CardState(
                state=State.REVIEW, stability=s, difficulty=d,
                due=now + timedelta(days=days), last_review=now,
                reps=reps, lapses=lapses, scheduled_days=days,
            )
        return out

    def review(self, card: CardState, rating: Rating | int, now: datetime | None = None) -> CardState:
        return self.preview(card, now)[Rating(rating)]


_DEFAULT = FSRSScheduler()


def get_scheduler(desired_retention: float | None = None) -> FSRSScheduler:
    """Scheduler mặc định, hoặc scheduler theo retention riêng của người dùng."""
    if desired_retention is None or abs(desired_retention - _DEFAULT.desired_retention) < 1e-9:
        return _DEFAULT
    return FSRSScheduler(desired_retention=desired_retention)


# ---------- cầu nối với ORM (duck typing) ----------
def card_from_progress(p: Any) -> CardState:
    return CardState(
        state=State(p.fsrs_state or 0),
        stability=float(p.stability or 0.0),
        difficulty=float(p.difficulty or 0.0),
        due=_opt_utc(p.due_at),
        last_review=_opt_utc(p.last_reviewed_at),
        reps=int(p.reps or 0),
        lapses=int(p.lapses or 0),
        scheduled_days=int(p.scheduled_days or 0),
    )


def apply_card_to_progress(p: Any, card: CardState) -> None:
    p.fsrs_state = int(card.state)
    p.stability = card.stability
    p.difficulty = card.difficulty
    p.due_at = card.due
    p.last_reviewed_at = card.last_review
    p.reps = card.reps
    p.lapses = card.lapses
    p.scheduled_days = card.scheduled_days


def interval_label(card: CardState, now: datetime | None = None) -> str:
    """Nhãn thời gian ôn tiếp theo, ví dụ '10 phút', '3 ngày', '2 tháng'."""
    if card.due is None:
        return "-"
    seconds = (_as_utc(card.due) - _as_utc(now)).total_seconds()
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} phút"
    if seconds < 86400:
        return f"{round(seconds / 3600)} giờ"
    days = round(seconds / 86400)
    if days < 30:
        return f"{days} ngày"
    if days < 365:
        return f"{round(days / 30)} tháng"
    return f"{round(days / 365, 1):g} năm"