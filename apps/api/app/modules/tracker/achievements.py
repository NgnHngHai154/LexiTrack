"""Thành tựu (FR-031).

Danh mục nằm trong code; DB chỉ lưu thành tựu đã mở khoá (user_achievements).
Service gọi `check_and_unlock` với tập sự kiện vừa xảy ra để chỉ kiểm tra thành tựu liên quan:

    word_learned | streak_updated | mastered | review_session_completed
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Iterable

from sqlalchemy import case, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.modules.learning.models import DailyNewWordCredit, UserVocabularyProgress, VocabStatus
from app.modules.tracker.models import UserAchievement
from app.modules.tracker.schemas import AchievementOut

MIN_COLLECTION_SIZE = 5      # collection phải có tối thiểu ngần này từ mới tính "Mastered Collection"
MIN_PERFECT_SESSION = 10     # phiên ôn "hoàn hảo" tối thiểu số câu

Check = Callable[[Session, uuid.UUID, dict[str, Any]], bool]


@dataclass(frozen=True)
class AchievementDef:
    code: str
    title: str
    description: str
    events: frozenset[str]
    check: Check


def _words_learned(db: Session, uid: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(DailyNewWordCredit)
                     .where(DailyNewWordCredit.user_id == uid)) or 0


def _has_mastered_collection(db: Session, uid: uuid.UUID, ctx: dict[str, Any]) -> bool:
    try:
        from app.modules.collection.models import CollectionVocabulary  # bảng nối collection <-> từ
    except ImportError:  # module collection chưa có
        return False
    P = UserVocabularyProgress
    not_mastered = func.sum(case((P.status != VocabStatus.MASTERED, 1), else_=0))
    q = (select(CollectionVocabulary.collection_id)
         .join(P, P.vocabulary_id == CollectionVocabulary.vocabulary_id)
         .where(P.user_id == uid)
         .group_by(CollectionVocabulary.collection_id)
         .having(func.count() >= MIN_COLLECTION_SIZE, not_mastered == 0)
         .limit(1))
    return db.scalar(q) is not None


ACHIEVEMENTS: tuple[AchievementDef, ...] = (
    AchievementDef("first_word", "First Word", "Học từ đầu tiên",
                   frozenset({"word_learned"}), lambda db, uid, c: _words_learned(db, uid) >= 1),
    AchievementDef("streak_7", "7-Day Streak", "Duy trì chuỗi 7 ngày học liên tiếp",
                   frozenset({"streak_updated"}), lambda db, uid, c: c.get("current_streak", 0) >= 7),
    AchievementDef("streak_30", "30-Day Streak", "Duy trì chuỗi 30 ngày học liên tiếp",
                   frozenset({"streak_updated"}), lambda db, uid, c: c.get("current_streak", 0) >= 30),
    AchievementDef("words_100", "100 Words Learned", "Đã học 100 từ",
                   frozenset({"word_learned"}), lambda db, uid, c: _words_learned(db, uid) >= 100),
    AchievementDef("words_500", "500 Words Learned", "Đã học 500 từ",
                   frozenset({"word_learned"}), lambda db, uid, c: _words_learned(db, uid) >= 500),
    AchievementDef("first_mastered_collection", "First Mastered Collection",
                   f"Một collection (từ {MIN_COLLECTION_SIZE} từ trở lên) có toàn bộ từ ở trạng thái Mastered",
                   frozenset({"mastered"}), _has_mastered_collection),
    AchievementDef("perfect_review_session", "Perfect Review Session",
                   f"Hoàn thành phiên ôn tập từ {MIN_PERFECT_SESSION} câu trở lên, không sai câu nào",
                   frozenset({"review_session_completed"}),
                   lambda db, uid, c: c.get("answers", 0) >= MIN_PERFECT_SESSION and c.get("all_correct", False)),
)
_BY_CODE = {a.code: a for a in ACHIEVEMENTS}

# Hook để gắn thông báo (FR-034) mà không phụ thuộc module notifications:
#   UNLOCK_HOOKS.append(lambda db, user_id, out: create_notification(...))
UNLOCK_HOOKS: list[Callable[[Session, uuid.UUID, AchievementOut], None]] = []


def to_out(d: AchievementDef, unlocked_at: datetime | None) -> AchievementOut:
    return AchievementOut(code=d.code, title=d.title, description=d.description,
                          unlocked=unlocked_at is not None, unlocked_at=unlocked_at)


def check_and_unlock(db: Session, user_id: uuid.UUID, events: Iterable[str],
                     ctx: dict[str, Any] | None = None) -> list[AchievementOut]:
    """Kiểm tra các thành tựu liên quan tới `events`; trả về danh sách vừa mở khoá.
    Chạy trong transaction của caller; INSERT ... ON CONFLICT DO NOTHING nên an toàn khi đồng thời."""
    events = set(events)
    if not events:
        return []
    ctx = ctx or {}
    already = set(db.scalars(select(UserAchievement.code).where(UserAchievement.user_id == user_id)))
    newly: list[AchievementOut] = []
    now = datetime.now(timezone.utc)

    for d in ACHIEVEMENTS:
        if d.code in already or not (d.events & events):
            continue
        if not d.check(db, user_id, ctx):
            continue
        inserted = db.execute(
            pg_insert(UserAchievement)
            .values(id=uuid.uuid4(), user_id=user_id, code=d.code, unlocked_at=now, context=ctx or None)
            .on_conflict_do_nothing(index_elements=["user_id", "code"])
            .returning(UserAchievement.id)
        ).first()
        if inserted:
            out = to_out(d, now)
            newly.append(out)
            for hook in UNLOCK_HOOKS:
                hook(db, user_id, out)
    return newly


def list_achievements(db: Session, user_id: uuid.UUID) -> list[AchievementOut]:
    unlocked = dict(db.execute(
        select(UserAchievement.code, UserAchievement.unlocked_at).where(UserAchievement.user_id == user_id)).all())
    return [to_out(d, unlocked.get(d.code)) for d in ACHIEVEMENTS]