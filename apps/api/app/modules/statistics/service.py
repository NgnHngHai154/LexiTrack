"""Thống kê & phân tích (FR-023..FR-027, BR-010).

Số liệu lấy từ lịch sử: `daily_activities` là bảng tổng hợp, có thể dựng lại từ
`study_records` + `daily_new_word_credits` bằng `reconcile_daily_activity`.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.modules.collection.models import Collection
from app.modules.collection.models import CollectionVocabulary as CV
from app.modules.learning.models import (
    DailyNewWordCredit,
    RecordKind,
    StudyRecord,
    VocabStatus,
)
from app.modules.learning.models import (
    UserVocabularyProgress as P,
)
from app.modules.learning.service import NotFoundError
from app.modules.review.service import sync_due_statuses
from app.modules.statistics.retention import RetentionTier, assess_progress
from app.modules.tracker import streak as trk
from app.modules.tracker.models import DailyActivity
from app.modules.vocabulary.models import Topic, Vocabulary, VocabularySense, vocabulary_topics

CEFR_ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]
MAX_RANGE_DAYS = 366


# ================================================================== schemas
class DashboardStats(BaseModel):
    total_saved: int
    total_learned: int
    learning_count: int
    mastered_count: int
    review_due_count: int
    new_words_today_remaining: int
    current_streak: int
    longest_streak: int


class DailyStatsRow(BaseModel):
    date: date
    new_words: int
    reviews: int
    total_answers: int
    correct_answers: int
    accuracy: float | None
    study_seconds: int
    goal_target: int
    completion_rate: float


class DailyStatsOut(BaseModel):
    start: date
    end: date
    rows: list[DailyStatsRow]
    total_new_words: int
    total_reviews: int
    total_study_seconds: int
    overall_accuracy: float | None
    days_goal_completed: int


class TimelinePoint(BaseModel):
    date: date
    learned: int
    cumulative_learned: int


class CollectionStatsOut(BaseModel):
    collection_id: UUID
    total: int
    new: int
    learning: int
    review: int
    mastered: int
    archived: int
    completion_rate: float            # (learning + review + mastered) / (total - archived)
    timeline: list[TimelinePoint]


class WordRetention(BaseModel):
    vocabulary_id: UUID
    word: str
    tier: RetentionTier
    score: float
    retrievability: float
    reasons: list[str]


class RetentionOverviewOut(BaseModel):
    total_assessed: int
    distribution: dict[str, int]
    average_score: float | None
    weakest: list[WordRetention]


class MistakeWord(BaseModel):
    vocabulary_id: UUID
    word: str
    wrong: int
    total: int


class FocusCollection(BaseModel):
    collection_id: UUID
    name: str
    learned: int
    weak_or_critical: int
    ratio: float


class WeakTopic(BaseModel):
    topic_id: UUID
    name: str
    not_mastered: int


class SuggestedWord(BaseModel):
    vocabulary_id: UUID
    word: str
    cefr_level: str | None


class RecommendationsOut(BaseModel):
    words_to_relearn: list[WordRetention]
    frequent_mistakes: list[MistakeWord]
    focus_collections: list[FocusCollection]
    weak_topics: list[WeakTopic]
    estimated_level: str | None
    suggested_new_words: list[SuggestedWord]


# ================================================================== FR-023
def get_dashboard(db: Session, user: Any) -> DashboardStats:
    now = datetime.now(UTC)
    today = trk.local_date(user.timezone, now)
    sync_due_statuses(db, user.id, now)

    total_saved = db.scalar(select(func.count()).select_from(Vocabulary).where(Vocabulary.user_id == user.id)) or 0
    by_status = dict(db.execute(select(P.status, func.count()).where(P.user_id == user.id).group_by(P.status)).all())
    learned = db.scalar(select(func.count()).select_from(P).where(P.user_id == user.id, P.reps > 0)) or 0
    due = db.scalar(select(func.count()).select_from(P).where(
        P.user_id == user.id, P.reps > 0, P.status != VocabStatus.ARCHIVED, P.due_at <= now)) or 0

    streak = trk.get_streak(db, user.id)
    goal = trk.get_daily_goal_status(db, user, today)
    return DashboardStats(
        total_saved=total_saved, total_learned=learned,
        learning_count=by_status.get(VocabStatus.LEARNING, 0),
        mastered_count=by_status.get(VocabStatus.MASTERED, 0),
        review_due_count=due, new_words_today_remaining=goal.remaining,
        current_streak=trk.effective_current_streak(streak, today),
        longest_streak=streak.longest_streak if streak else 0)


# ================================================================== FR-024
def get_daily_stats(db: Session, user: Any, start: date | None = None, end: date | None = None) -> DailyStatsOut:
    today = trk.local_date(user.timezone)
    end = end or today
    start = start or end - timedelta(days=29)
    if start > end:
        raise NotFoundError("Khoảng thời gian không hợp lệ")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise NotFoundError(f"Khoảng thời gian tối đa {MAX_RANGE_DAYS} ngày")

    acts = {a.activity_date: a for a in db.scalars(select(DailyActivity).where(
        DailyActivity.user_id == user.id, DailyActivity.activity_date >= start, DailyActivity.activity_date <= end))}
    default_target = max(1, int(getattr(user, "daily_goal", None) or trk.DEFAULT_DAILY_GOAL))

    rows: list[DailyStatsRow] = []
    d = start
    while d <= end:
        a = acts.get(d)
        target = a.goal_target if a else default_target
        new = a.new_words_completed if a else 0
        total = a.total_answers if a else 0
        correct = a.correct_answers if a else 0
        rows.append(DailyStatsRow(
            date=d, new_words=new, reviews=a.reviews_completed if a else 0, total_answers=total,
            correct_answers=correct, accuracy=round(correct / total, 4) if total else None,
            study_seconds=a.study_seconds if a else 0, goal_target=target,
            completion_rate=round(min(1.0, new / target), 4)))
        d += timedelta(days=1)

    total_answers = sum(r.total_answers for r in rows)
    total_correct = sum(r.correct_answers for r in rows)
    return DailyStatsOut(
        start=start, end=end, rows=rows,
        total_new_words=sum(r.new_words for r in rows), total_reviews=sum(r.reviews for r in rows),
        total_study_seconds=sum(r.study_seconds for r in rows),
        overall_accuracy=round(total_correct / total_answers, 4) if total_answers else None,
        days_goal_completed=sum(1 for a in acts.values() if a.goal_completed))


# ================================================================== FR-025
def get_collection_stats(db: Session, user: Any, collection_id: UUID, days: int = 30) -> CollectionStatsOut:
    if db.scalar(select(Collection.id).where(Collection.id == collection_id, Collection.user_id == user.id)) is None:
        raise NotFoundError("Không tìm thấy collection")
    sync_due_statuses(db, user.id)

    total = db.scalar(select(func.count()).select_from(CV).where(CV.collection_id == collection_id)) or 0
    by_status = dict(db.execute(
        select(P.status, func.count()).join(CV, CV.vocabulary_id == P.vocabulary_id)
        .where(CV.collection_id == collection_id, P.user_id == user.id).group_by(P.status)).all())
    learning = by_status.get(VocabStatus.LEARNING, 0)
    review = by_status.get(VocabStatus.REVIEW, 0)
    mastered = by_status.get(VocabStatus.MASTERED, 0)
    archived = by_status.get(VocabStatus.ARCHIVED, 0)
    new = max(0, total - learning - review - mastered - archived)  # từ chưa có dòng tiến độ cũng là New
    active = total - archived

    # Tiến độ theo thời gian: số từ mới được học mỗi ngày trong collection (từ daily_new_word_credits)
    today = trk.local_date(user.timezone)
    start = today - timedelta(days=days - 1)
    base = db.scalar(select(func.count()).select_from(DailyNewWordCredit)
                     .join(CV, CV.vocabulary_id == DailyNewWordCredit.vocabulary_id)
                     .where(DailyNewWordCredit.user_id == user.id, CV.collection_id == collection_id,
                            DailyNewWordCredit.activity_date < start)) or 0
    per_day = dict(db.execute(
        select(DailyNewWordCredit.activity_date, func.count())
        .join(CV, CV.vocabulary_id == DailyNewWordCredit.vocabulary_id)
        .where(DailyNewWordCredit.user_id == user.id, CV.collection_id == collection_id,
               DailyNewWordCredit.activity_date >= start)
        .group_by(DailyNewWordCredit.activity_date)).all())
    timeline, cumulative = [], base
    for i in range(days):
        d = start + timedelta(days=i)
        cumulative += per_day.get(d, 0)
        timeline.append(TimelinePoint(date=d, learned=per_day.get(d, 0), cumulative_learned=cumulative))

    return CollectionStatsOut(
        collection_id=collection_id, total=total, new=new, learning=learning, review=review,
        mastered=mastered, archived=archived,
        completion_rate=round((learning + review + mastered) / active, 4) if active > 0 else 0.0,
        timeline=timeline)


# ================================================================== FR-026
def _learned_rows(db: Session, user_id: UUID, collection_id: UUID | None = None):
    stmt = (select(P, Vocabulary.word).join(Vocabulary, Vocabulary.id == P.vocabulary_id)
            .where(P.user_id == user_id, P.reps > 0, P.status != VocabStatus.ARCHIVED))
    if collection_id is not None:
        stmt = stmt.join(CV, CV.vocabulary_id == P.vocabulary_id).where(CV.collection_id == collection_id)
    return db.execute(stmt).all()


def _word_retention(p: P, word: str, now: datetime) -> WordRetention:
    r = assess_progress(p, now)
    return WordRetention(vocabulary_id=p.vocabulary_id, word=word, tier=r.tier, score=r.score,
                         retrievability=r.retrievability, reasons=list(r.reasons))


def get_retention_overview(db: Session, user: Any, collection_id: UUID | None = None,
                           weakest_limit: int = 20) -> RetentionOverviewOut:
    now = datetime.now(UTC)
    items = [_word_retention(p, w, now) for p, w in _learned_rows(db, user.id, collection_id)]
    dist = Counter(i.tier.value for i in items)
    items.sort(key=lambda i: i.score)
    return RetentionOverviewOut(
        total_assessed=len(items),
        distribution={t.value: dist.get(t.value, 0) for t in RetentionTier},
        average_score=round(sum(i.score for i in items) / len(items), 4) if items else None,
        weakest=items[:weakest_limit])


# ================================================================== FR-027
def get_recommendations(db: Session, user: Any, limit: int = 10) -> RecommendationsOut:
    now = datetime.now(UTC)
    rows = _learned_rows(db, user.id)

    # 1) Từ cần học lại: Critical trước, rồi Weak
    scored = [(p, _word_retention(p, w, now)) for p, w in rows]
    relearn = sorted((wr for _, wr in scored if wr.tier in (RetentionTier.CRITICAL, RetentionTier.WEAK)),
                     key=lambda w: w.score)[:limit]

    # 2) Từ hay trả lời sai trong 30 ngày gần đây
    S = StudyRecord
    wrong_expr = func.sum(case((S.is_correct.is_(False), 1), else_=0))
    mistakes = db.execute(
        select(S.vocabulary_id, Vocabulary.word, wrong_expr.label("wrong"), func.count().label("total"))
        .join(Vocabulary, Vocabulary.id == S.vocabulary_id)
        .where(S.user_id == user.id, S.answered_at >= now - timedelta(days=30))
        .group_by(S.vocabulary_id, Vocabulary.word).having(wrong_expr >= 3)
        .order_by(wrong_expr.desc()).limit(limit)).all()

    # 3) Collection cần tập trung: tỷ lệ Weak/Critical cao nhất
    names = dict(db.execute(select(Collection.id, Collection.name).where(Collection.user_id == user.id)).all())
    tier_by_vocab = {p.vocabulary_id: wr.tier for p, wr in scored}
    agg: dict[UUID, list[int]] = defaultdict(lambda: [0, 0])
    for cid, vid in db.execute(select(CV.collection_id, CV.vocabulary_id).where(
            CV.collection_id.in_(list(names)), CV.vocabulary_id.in_(list(tier_by_vocab)))).all():
        agg[cid][0] += 1
        agg[cid][1] += tier_by_vocab[vid] in (RetentionTier.WEAK, RetentionTier.CRITICAL)
    focus = sorted(
        (FocusCollection(collection_id=cid, name=names[cid], learned=n, weak_or_critical=w, ratio=round(w / n, 4))
         for cid, (n, w) in agg.items() if n >= 5 and w > 0),
        key=lambda f: f.ratio, reverse=True)[:3]

    # 4) Chủ đề có nhiều từ chưa ghi nhớ
    cnt = func.count(func.distinct(P.vocabulary_id))
    topics = [WeakTopic(topic_id=t, name=n, not_mastered=c) for t, n, c in db.execute(
        select(Topic.id, Topic.name, cnt)
        .join(vocabulary_topics, vocabulary_topics.c.topic_id == Topic.id)
        .join(P, P.vocabulary_id == vocabulary_topics.c.vocabulary_id)
        .where(P.user_id == user.id, P.status.not_in([VocabStatus.MASTERED, VocabStatus.ARCHIVED]))
        .group_by(Topic.id, Topic.name).having(cnt >= 3).order_by(cnt.desc()).limit(5)).all()]

    # 5) Từ mới phù hợp trình độ: trình độ ước lượng = CEFR cao nhất có >= 5 từ Mastered/đang ổn định
    mastered_levels: Counter[str] = Counter()
    mastered_rows = db.execute(
        select(Vocabulary.id, VocabularySense.cefr_level)
        .join(P, P.vocabulary_id == Vocabulary.id)
        .join(VocabularySense, VocabularySense.vocabulary_id == Vocabulary.id)
        .where(P.user_id == user.id, P.status == VocabStatus.MASTERED,
               VocabularySense.cefr_level.is_not(None))
        .group_by(Vocabulary.id, VocabularySense.cefr_level)
    ).all()
    for _, level_name in mastered_rows:
        if level_name is not None:
            mastered_levels[level_name] += 1
    level = None
    for lv in CEFR_ORDER:
        if mastered_levels.get(lv, 0) >= 5:
            level = lv
    target_levels = [level] if level else []
    if level and CEFR_ORDER.index(level) < len(CEFR_ORDER) - 1:
        target_levels.append(CEFR_ORDER[CEFR_ORDER.index(level) + 1])
    if not target_levels:
        target_levels = [CEFR_ORDER[0], CEFR_ORDER[1]]

    suggested = db.execute(
        select(Vocabulary.id, Vocabulary.word, func.min(VocabularySense.cefr_level))
        .join(VocabularySense, VocabularySense.vocabulary_id == Vocabulary.id)
        .outerjoin(P, P.vocabulary_id == Vocabulary.id)
        .where(Vocabulary.user_id == user.id, VocabularySense.cefr_level.in_(target_levels),
               (P.id.is_(None)) | (P.status == VocabStatus.NEW))
        .group_by(Vocabulary.id, Vocabulary.word)
        .order_by(func.min(VocabularySense.cefr_level), Vocabulary.created_at).limit(limit)).all()

    return RecommendationsOut(
        words_to_relearn=relearn,
        frequent_mistakes=[MistakeWord(vocabulary_id=v, word=w, wrong=int(x), total=t) for v, w, x, t in mistakes],
        focus_collections=focus, weak_topics=topics, estimated_level=level,
        suggested_new_words=[SuggestedWord(vocabulary_id=i, word=w, cefr_level=c) for i, w, c in suggested])


# ================================================================== đối soát dữ liệu
def reconcile_daily_activity(db: Session, user: Any, start: date, end: date) -> dict[str, Any]:
    """Dựng lại bộ đếm của `daily_activities` từ study_records và daily_new_word_credits (SDD mục 15).

    - Chỉ sửa các bộ đếm; KHÔNG tự bật/tắt `goal_completed` hay streak (tránh làm lệch/gian lận streak).
      Trường hợp lệch mục tiêu được trả về trong `mismatches` để người vận hành xem xét.
    - Gọi `tracker.streak.rebuild_streak_from_history` riêng nếu thực sự cần dựng lại streak.
    """
    S = StudyRecord
    answers = {r.activity_date: r for r in db.execute(
        select(S.activity_date, func.count().label("total"),
               func.count().filter(S.is_correct.is_(True)).label("correct"),
               func.coalesce(func.sum(func.ceil(func.least(S.response_time_ms, trk.MAX_ANSWER_MS) / 1000.0)), 0)
               .label("seconds"))
        .where(S.user_id == user.id, S.activity_date >= start, S.activity_date <= end)
        .group_by(S.activity_date)).all()}
    reviews = dict(db.execute(
        select(S.activity_date, func.count(func.distinct(S.vocabulary_id)))
        .where(S.user_id == user.id, S.record_kind == RecordKind.REVIEW,
               S.activity_date >= start, S.activity_date <= end).group_by(S.activity_date)).all())
    credits = dict(db.execute(
        select(DailyNewWordCredit.activity_date, func.count())
        .where(DailyNewWordCredit.user_id == user.id, DailyNewWordCredit.activity_date >= start,
               DailyNewWordCredit.activity_date <= end).group_by(DailyNewWordCredit.activity_date)).all())

    updated, mismatches = 0, []
    for d in sorted(set(answers) | set(reviews) | set(credits)):
        act = trk.get_or_create_activity(db, user, d)
        a = answers.get(d)
        want = dict(
            new_words_completed=credits.get(d, 0), reviews_completed=reviews.get(d, 0),
            total_answers=a.total if a else 0, correct_answers=a.correct if a else 0,
            study_seconds=int(a.seconds) if a else 0)
        if any(getattr(act, k) != v for k, v in want.items()):
            for k, v in want.items():
                setattr(act, k, v)
            updated += 1
        if (act.new_words_completed >= act.goal_target) != act.goal_completed:
            mismatches.append({"date": d.isoformat(), "goal_completed": act.goal_completed,
                               "new_words": act.new_words_completed, "goal_target": act.goal_target})
    db.commit()
    return {"days_checked": len(set(answers) | set(reviews) | set(credits)), "days_updated": updated,
            "goal_mismatches": mismatches}
