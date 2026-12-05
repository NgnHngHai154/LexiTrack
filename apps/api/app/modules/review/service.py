"""Nghiệp vụ ôn tập Spaced Repetition (UC-03, FR-019..FR-022, BR-008).

- Ôn tập KHÔNG tính vào mục tiêu từ mới và KHÔNG tăng streak (BR-008).
- Mỗi lần ôn: chấm câu hỏi -> rating (sai luôn là Again; đúng thì dùng mức tự đánh giá) -> FSRS -> cập nhật
  trạng thái -> ghi study_records -> cộng thống kê ngày. Idempotent theo `client_request_id`.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import exists, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.modules.learning import quiz_generator as qg
from app.modules.learning.models import (
    LearningSession, QuizType, RecordKind, SessionStatus, SessionType, StudyRecord,
    UserVocabularyProgress as Progress, VocabStatus,
)
from app.modules.learning.schemas import QuizQuestionOut, WordCardOut
from app.modules.learning.service import (
    ConflictError, NotFoundError, ValidationFailed, distractor_pool, get_owned_vocab,
)
from app.modules.learning.state_machine import refresh_status
from app.modules.review.fsrs_scheduler import (
    Rating, State, apply_card_to_progress, card_from_progress, get_scheduler, interval_label,
)
from app.modules.review.schemas import (
    ReviewDashboardOut, ReviewItemOut, ReviewQueueOut, ReviewSessionOut, ReviewSessionSummaryOut,
    ReviewSubmitIn, ReviewSubmitOut,
)
from app.modules.statistics.retention import RetentionTier, assess_progress
from app.modules.tracker import achievements as ach
from app.modules.tracker import streak as trk
from app.modules.vocabulary.models import Vocabulary

MAX_QUEUE = 100
CANDIDATE_ROWS = 300          # lấy tối đa ngần này từ đến hạn rồi sắp theo xác suất nhớ
REQUEUE_WINDOW = timedelta(hours=1)
PERFECT_MIN_ANSWERS = ach.MIN_PERFECT_SESSION


class NothingDueError(ConflictError):
    code = "nothing_due"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


# ------------------------------------------------------------------ trạng thái "đến hạn"
def sync_due_statuses(db: Session, user_id: UUID | None = None, now: datetime | None = None) -> int:
    """Đưa các từ đã đến hạn (FSRS state = Review) sang trạng thái `review`.
    Gọi trước khi đọc dashboard/hàng đợi."""
    now = now or _now()
    stmt = (update(Progress)
            .where(Progress.fsrs_state == int(State.REVIEW), Progress.due_at <= now,
                   Progress.status.in_([VocabStatus.LEARNING, VocabStatus.MASTERED])))
    if user_id is not None:
        stmt = stmt.where(Progress.user_id == user_id)
    count = db.execute(stmt.execution_options(synchronize_session=False)).rowcount or 0
    db.commit()
    return count


# ------------------------------------------------------------------ dashboard
def get_dashboard(db: Session, user: Any) -> ReviewDashboardOut:
    now = _now()
    today = trk.local_date(user.timezone, now)
    day_start, day_end = trk.local_day_bounds(user.timezone, today)
    sync_due_statuses(db, user.id, now)

    due_rows = list(db.scalars(select(Progress).where(
        Progress.user_id == user.id, Progress.status != VocabStatus.ARCHIVED,
        Progress.reps > 0, Progress.due_at < day_end)))
    overdue = sum(1 for p in due_rows if _utc(p.due_at) < day_start)
    priority = sum(1 for p in due_rows
                   if assess_progress(p, now).tier in (RetentionTier.WEAK, RetentionTier.CRITICAL))

    S = StudyRecord
    base = (S.user_id == user.id, S.record_kind == RecordKind.REVIEW, S.activity_date == today)
    reviewed = db.scalar(select(func.count(func.distinct(S.vocabulary_id))).where(*base)) or 0
    wrong = db.scalar(select(func.count(func.distinct(S.vocabulary_id))).where(*base, S.is_correct.is_(False))) or 0

    return ReviewDashboardOut(due_today=len(due_rows), overdue=overdue, reviewed_today=reviewed,
                              wrong_today=wrong, priority=priority)


# ------------------------------------------------------------------ hàng đợi
def get_queue(db: Session, user: Any, limit: int = 20, collection_id: UUID | None = None) -> ReviewQueueOut:
    now = _now()
    limit = max(1, min(limit, MAX_QUEUE))
    sync_due_statuses(db, user.id, now)

    cond = [Progress.user_id == user.id, Progress.status != VocabStatus.ARCHIVED,
            Progress.reps > 0, Progress.due_at <= now]
    stmt = (select(Progress, Vocabulary).join(Vocabulary, Vocabulary.id == Progress.vocabulary_id)
            .where(*cond).options(selectinload(Vocabulary.senses)))
    count_stmt = select(func.count()).select_from(Progress).where(*cond)
    if collection_id is not None:
        from app.modules.collection.models import CollectionVocabulary
        join_cv = CollectionVocabulary.vocabulary_id == Progress.vocabulary_id
        stmt = stmt.join(CollectionVocabulary, join_cv).where(CollectionVocabulary.collection_id == collection_id)
        count_stmt = count_stmt.join(CollectionVocabulary, join_cv).where(
            CollectionVocabulary.collection_id == collection_id)

    rows = db.execute(stmt.order_by(Progress.due_at).limit(CANDIDATE_ROWS)).all()
    total_due = db.scalar(count_stmt) or 0

    scheduler = get_scheduler()
    scored = []
    for p, v in rows:
        card = card_from_progress(p)
        scored.append((scheduler.retrievability(card, now), p, v, card))
    scored.sort(key=lambda t: t[0])             # xác suất nhớ thấp nhất ôn trước
    chosen = scored[:limit]

    pool = distractor_pool(db, user.id, [p.vocabulary_id for _, p, _, _ in chosen])
    rng = random.Random()
    items: list[ReviewItemOut] = []
    for r, p, v, card in chosen:
        content = qg.build_word_content(v)
        preview = scheduler.preview(card, now)
        due = _utc(p.due_at)
        items.append(ReviewItemOut(
            card=WordCardOut.from_content(content, p.status),
            question=QuizQuestionOut.from_question(qg.plan_review_question(content, pool, rng, p.lapses)),
            retrievability=round(r, 4),
            overdue_days=round(max(0.0, (now - due).total_seconds() / 86400), 2) if due else 0.0,
            next_intervals={rt.name.lower(): interval_label(c, now) for rt, c in preview.items()},
        ))
    return ReviewQueueOut(total_due=total_due, items=items)


# ------------------------------------------------------------------ phiên ôn tập
def start_session(db: Session, user: Any, limit: int = 20, collection_id: UUID | None = None) -> ReviewSessionOut:
    queue = get_queue(db, user, limit, collection_id)
    if not queue.items:
        raise NothingDueError("Hiện không có từ nào đến hạn ôn tập")
    try:
        db.execute(update(LearningSession).where(
            LearningSession.user_id == user.id, LearningSession.session_type == SessionType.REVIEW,
            LearningSession.status == SessionStatus.IN_PROGRESS).values(status=SessionStatus.ABANDONED))
        session = LearningSession(
            user_id=user.id, session_type=SessionType.REVIEW, status=SessionStatus.IN_PROGRESS,
            activity_date=trk.local_date(user.timezone),
            vocabulary_ids=[str(i.card.vocabulary_id) for i in queue.items])
        db.add(session)
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return ReviewSessionOut(session_id=session.id, status=session.status, queue=queue)


def complete_session(db: Session, user: Any, session_id: UUID) -> ReviewSessionSummaryOut:
    try:
        session = db.scalar(select(LearningSession).where(
            LearningSession.id == session_id, LearningSession.user_id == user.id,
            LearningSession.session_type == SessionType.REVIEW))
        if session is None:
            raise NotFoundError("Không tìm thấy phiên ôn tập")

        total, correct, again = db.execute(
            select(func.count(), func.count().filter(StudyRecord.is_correct.is_(True)),
                   func.count().filter(StudyRecord.rating == int(Rating.AGAIN)))
            .where(StudyRecord.session_id == session.id)).one()
        perfect = total >= PERFECT_MIN_ANSWERS and correct == total and again == 0

        newly = []
        if session.status == SessionStatus.IN_PROGRESS:
            session.status = SessionStatus.COMPLETED
            session.completed_at = _now()
            newly = ach.check_and_unlock(db, user.id, {"review_session_completed"},
                                         {"answers": total, "all_correct": perfect})
        out = ReviewSessionSummaryOut(
            session_id=session.id, status=session.status, total_answers=total, correct_answers=correct,
            accuracy=round(correct / total, 4) if total else None, again_count=again, perfect=perfect,
            newly_unlocked=newly)
        db.commit()
        return out
    except BaseException:
        db.rollback()
        raise


# ------------------------------------------------------------------ nộp kết quả một lần ôn
def submit_review(db: Session, user: Any, data: ReviewSubmitIn) -> ReviewSubmitOut:
    existing = _find_record(db, user.id, data.client_request_id)
    if existing is not None:
        return _replay(db, user, existing)
    try:
        out = _submit_tx(db, user, data)
        db.commit()
        return out
    except IntegrityError:
        db.rollback()
        existing = _find_record(db, user.id, data.client_request_id)
        if existing is not None:
            return _replay(db, user, existing)
        raise
    except BaseException:
        db.rollback()
        raise


def _find_record(db: Session, user_id: UUID, client_request_id: str) -> StudyRecord | None:
    return db.scalar(select(StudyRecord).where(
        StudyRecord.user_id == user_id, StudyRecord.client_request_id == client_request_id))


def _submit_tx(db: Session, user: Any, data: ReviewSubmitIn) -> ReviewSubmitOut:
    now = _now()
    today = trk.local_date(user.timezone, now)

    session = None
    if data.session_id is not None:
        session = db.scalar(select(LearningSession).where(
            LearningSession.id == data.session_id, LearningSession.user_id == user.id,
            LearningSession.session_type == SessionType.REVIEW))
        if session is None:
            raise NotFoundError("Không tìm thấy phiên ôn tập")
        if session.status != SessionStatus.IN_PROGRESS:
            raise ConflictError("Phiên ôn tập đã kết thúc")

    vocab = get_owned_vocab(db, user.id, data.vocabulary_id)
    content = qg.build_word_content(vocab, data.sense_id)
    try:
        ev = qg.evaluate(content, data.quiz_type, data.answer, data.rating)
    except ValueError as exc:
        raise ValidationFailed(str(exc)) from exc

    progress = db.execute(
        select(Progress).where(Progress.vocabulary_id == vocab.id, Progress.user_id == user.id)
        .with_for_update().execution_options(populate_existing=True)).scalar_one_or_none()
    if progress is None or progress.reps == 0 or progress.fsrs_state == int(State.NEW):
        raise ConflictError("Từ chưa được học nên chưa thể ôn tập")
    if progress.status == VocabStatus.ARCHIVED:
        raise ConflictError("Từ đã được lưu trữ")
    old_status = progress.status

    already_reviewed_today = db.scalar(select(exists().where(
        StudyRecord.user_id == user.id, StudyRecord.vocabulary_id == vocab.id,
        StudyRecord.record_kind == RecordKind.REVIEW, StudyRecord.activity_date == today)))

    card = get_scheduler().review(card_from_progress(progress), ev.rating, now)
    apply_card_to_progress(progress, card)
    progress.correct_count += int(ev.is_correct)
    progress.wrong_count += int(not ev.is_correct)
    progress.consecutive_correct = progress.consecutive_correct + 1 if ev.is_correct else 0
    _, new_status = refresh_status(progress, now)

    record = StudyRecord(
        user_id=user.id, vocabulary_id=vocab.id, sense_id=content.sense_id,
        session_id=session.id if session else None, record_kind=RecordKind.REVIEW,
        quiz_type=QuizType(data.quiz_type), is_correct=ev.is_correct, rating=int(ev.rating),
        response_time_ms=data.response_time_ms, is_new_word=False,   # BR-008
        client_request_id=data.client_request_id, activity_date=today, answered_at=now)
    db.add(record)
    db.flush()

    trk.record_answer(db, user, today, is_correct=ev.is_correct, response_time_ms=data.response_time_ms,
                      counted_review_word=not already_reviewed_today)

    newly = []
    if new_status == VocabStatus.MASTERED and old_status != VocabStatus.MASTERED:
        newly = ach.check_and_unlock(db, user.id, {"mastered"})

    return ReviewSubmitOut(
        record_id=record.id, is_correct=ev.is_correct, correct_answer=ev.correct_answer, rating=int(ev.rating),
        status=new_status, due_at=card.due, interval_days=card.scheduled_days,
        requeue_soon=bool(card.due and card.due - now < REQUEUE_WINDOW), newly_unlocked=newly)


def _replay(db: Session, user: Any, record: StudyRecord) -> ReviewSubmitOut:
    progress = db.scalar(select(Progress).where(
        Progress.user_id == user.id, Progress.vocabulary_id == record.vocabulary_id))
    due = _utc(progress.due_at) if progress else None
    return ReviewSubmitOut(
        record_id=record.id, duplicate=True, is_correct=record.is_correct, correct_answer=None,
        rating=record.rating, status=progress.status if progress else VocabStatus.NEW, due_at=due,
        interval_days=progress.scheduled_days if progress else 0,
        requeue_soon=bool(due and due - _now() < REQUEUE_WINDOW))