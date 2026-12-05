"""Nghiệp vụ học từ mới (UC-02, FR-016..FR-018, FR-029, BR-007..BR-012).

Luồng một câu trả lời (`submit_record`), toàn bộ trong MỘT transaction:
  1. Idempotent theo `client_request_id`.
  2. Khoá dòng tiến độ của từ (SELECT ... FOR UPDATE).
  3. Chấm bài -> rating (sai luôn là Again).
  4. Lần chạm đầu tiên của từ: cập nhật lịch FSRS. Các câu sau trong cùng phiên chỉ ghi nhận kết quả.
  5. Ghi study_records + cộng thống kê ngày.
  6. Nếu từ là từ mới của phiên này và trả lời hợp lệ -> `credit_new_word` (unique constraint chống trùng).
  7. Hoàn thành mục tiêu lần đầu trong ngày -> update_streak (khoá user_streaks) -> kiểm tra thành tựu.
"""
from __future__ import annotations

import random
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.modules.learning import quiz_generator as qg
from app.modules.learning.models import (
    DailyNewWordCredit, LearningSession, QuizType, RecordKind, SessionStatus, SessionType,
    StudyRecord, UserVocabularyProgress as Progress, VocabStatus,
)
from app.modules.learning.schemas import (
    AnswerIn, LearningItemOut, LearningSessionOut, QuizQuestionOut, RecordOut, SessionStartIn,
    SessionSummaryOut, TodayOut, WordCardOut,
)
from app.modules.learning.state_machine import refresh_status
from app.modules.review.fsrs_scheduler import Rating, apply_card_to_progress, card_from_progress, get_scheduler
from app.modules.tracker import achievements as ach
from app.modules.tracker import streak as trk
from app.modules.tracker.models import UserStreak
from app.modules.vocabulary.models import Vocabulary

MAX_SESSION_WORDS = 50
DISTRACTOR_POOL_SIZE = 40


# ------------------------------------------------------------------ lỗi nghiệp vụ
class DomainError(Exception):
    status_code = 400
    code = "bad_request"


class NotFoundError(DomainError):
    status_code, code = 404, "not_found"


class ConflictError(DomainError):
    status_code, code = 409, "conflict"


class NoNewWordsError(ConflictError):
    code = "no_new_words"


class ValidationFailed(DomainError):
    status_code, code = 422, "validation_failed"


def to_http(exc: DomainError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": str(exc)})


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------ truy vấn dùng chung
def get_or_create_progress(db: Session, user_id: UUID, vocabulary_id: UUID, *, lock: bool = False) -> Progress:
    db.execute(
        pg_insert(Progress)
        .values(id=uuid.uuid4(), vocabulary_id=vocabulary_id, user_id=user_id, status=VocabStatus.NEW)
        .on_conflict_do_nothing(index_elements=["vocabulary_id"])
    )
    stmt = select(Progress).where(Progress.vocabulary_id == vocabulary_id, Progress.user_id == user_id)
    if lock:
        stmt = stmt.with_for_update()
    return db.execute(stmt.execution_options(populate_existing=True)).scalar_one()


def get_owned_vocab(db: Session, user_id: UUID, vocabulary_id: UUID) -> Vocabulary:
    vocab = db.scalar(select(Vocabulary).where(Vocabulary.id == vocabulary_id, Vocabulary.user_id == user_id)
                      .options(selectinload(Vocabulary.senses)))
    if vocab is None:
        raise NotFoundError("Không tìm thấy từ vựng")
    return vocab


def distractor_pool(db: Session, user_id: UUID, exclude_ids: list[UUID]) -> list[qg.WordContent]:
    stmt = (select(Vocabulary).where(Vocabulary.user_id == user_id)
            .options(selectinload(Vocabulary.senses)).order_by(func.random()).limit(DISTRACTOR_POOL_SIZE))
    if exclude_ids:
        stmt = stmt.where(Vocabulary.id.not_in(exclude_ids))
    return [qg.build_word_content(v, include_example=False) for v in db.scalars(stmt)]


def _find_record(db: Session, user_id: UUID, client_request_id: str) -> StudyRecord | None:
    return db.scalar(select(StudyRecord).where(
        StudyRecord.user_id == user_id, StudyRecord.client_request_id == client_request_id))


def _get_session(db: Session, user_id: UUID, session_id: UUID) -> LearningSession:
    s = db.scalar(select(LearningSession).where(LearningSession.id == session_id, LearningSession.user_id == user_id))
    if s is None:
        raise NotFoundError("Không tìm thấy phiên học")
    return s


def _new_words_stmt(user_id: UUID, collection_id: UUID | None):
    P = Progress
    stmt = (select(Vocabulary).outerjoin(P, P.vocabulary_id == Vocabulary.id)
            .where(Vocabulary.user_id == user_id, or_(P.id.is_(None), P.status == VocabStatus.NEW)))
    if collection_id is not None:
        from app.modules.collection.models import CollectionVocabulary
        stmt = (stmt.join(CollectionVocabulary, CollectionVocabulary.vocabulary_id == Vocabulary.id)
                .where(CollectionVocabulary.collection_id == collection_id))
    return stmt


def _open_learn_session(db: Session, user_id: UUID, today: date) -> LearningSession | None:
    return db.scalar(
        select(LearningSession).where(
            LearningSession.user_id == user_id, LearningSession.session_type == SessionType.LEARN,
            LearningSession.status == SessionStatus.IN_PROGRESS, LearningSession.activity_date == today)
        .order_by(LearningSession.started_at.desc()).limit(1))


# ------------------------------------------------------------------ tổng quan & mở phiên
def today_overview(db: Session, user: Any) -> TodayOut:
    today = trk.local_date(user.timezone)
    available = db.scalar(select(func.count()).select_from(_new_words_stmt(user.id, None).subquery())) or 0
    open_s = _open_learn_session(db, user.id, today)
    return TodayOut(goal=trk.get_daily_goal_status(db, user, today), new_words_available=available,
                    open_session_id=open_s.id if open_s else None)


def start_session(db: Session, user: Any, req: SessionStartIn | None = None) -> LearningSessionOut:
    req = req or SessionStartIn()
    now = _now()
    today = trk.local_date(user.timezone, now)
    try:
        open_s = _open_learn_session(db, user.id, today)
        if open_s is not None and req.collection_id is None:
            out = _build_session_out(db, user, open_s, resumed=True)
            db.commit()
            return out

        goal = trk.get_daily_goal_status(db, user, today)
        # Đã đạt mục tiêu vẫn cho học thêm (ngày "vượt mục tiêu").
        limit = min(req.limit or (goal.remaining if goal.remaining > 0 else goal.target), MAX_SESSION_WORDS)
        vocabs = list(db.scalars(
            _new_words_stmt(user.id, req.collection_id).order_by(Vocabulary.created_at).limit(limit)))
        if not vocabs:
            raise NoNewWordsError("Không còn từ mới để học")

        session = LearningSession(
            user_id=user.id, session_type=SessionType.LEARN, status=SessionStatus.IN_PROGRESS,
            activity_date=today, vocabulary_ids=[str(v.id) for v in vocabs], started_at=now)
        db.add(session)
        db.flush()
        for v in vocabs:
            get_or_create_progress(db, user.id, v.id)

        out = _build_session_out(db, user, session, resumed=False)
        db.commit()
        return out
    except BaseException:
        db.rollback()
        raise


def get_session(db: Session, user: Any, session_id: UUID) -> LearningSessionOut:
    session = _get_session(db, user.id, session_id)
    if session.session_type != SessionType.LEARN:
        raise NotFoundError("Không tìm thấy phiên học")
    return _build_session_out(db, user, session, resumed=True)


def _build_session_out(db: Session, user: Any, session: LearningSession, resumed: bool) -> LearningSessionOut:
    ids = [UUID(x) for x in session.vocabulary_ids]
    by_id = {v.id: v for v in db.scalars(
        select(Vocabulary).where(Vocabulary.id.in_(ids), Vocabulary.user_id == user.id)
        .options(selectinload(Vocabulary.senses)))}
    statuses = dict(db.execute(select(Progress.vocabulary_id, Progress.status)
                               .where(Progress.user_id == user.id, Progress.vocabulary_id.in_(ids))).all())
    credited = set(db.scalars(select(DailyNewWordCredit.vocabulary_id).where(
        DailyNewWordCredit.user_id == user.id, DailyNewWordCredit.activity_date == session.activity_date,
        DailyNewWordCredit.vocabulary_id.in_(ids))))
    pool = distractor_pool(db, user.id, ids)
    rng = random.Random()

    items: list[LearningItemOut] = []
    for vid in ids:
        vocab = by_id.get(vid)
        if vocab is None:  # từ đã bị xoá giữa chừng
            continue
        content = qg.build_word_content(vocab)
        items.append(LearningItemOut(
            card=WordCardOut.from_content(content, statuses.get(vid)),
            questions=[QuizQuestionOut.from_question(q) for q in qg.plan_learning_questions(content, pool, rng)],
            credited=vid in credited,
        ))
    return LearningSessionOut(
        session_id=session.id, status=session.status, resumed=resumed, started_at=session.started_at,
        goal=trk.get_daily_goal_status(db, user, session.activity_date), items=items)


# ------------------------------------------------------------------ ghi nhận từ mới vào mục tiêu ngày
@dataclass
class CreditResult:
    credited: bool
    status: Any                    # DailyGoalStatus
    streak: UserStreak | None      # có giá trị khi vừa hoàn thành mục tiêu ngày


def credit_new_word(db: Session, user: Any, vocabulary_id: UUID, study_record: StudyRecord,
                    activity_date: date) -> CreditResult:
    """SDD v1.1 mục 6. Chạy trong transaction của caller.
    Chỉ khi INSERT vào daily_new_word_credits thành công mới tăng new_words_completed (BR-012)."""
    inserted = db.execute(
        pg_insert(DailyNewWordCredit)
        .values(id=uuid.uuid4(), user_id=user.id, activity_date=activity_date,
                vocabulary_id=vocabulary_id, study_record_id=study_record.id)
        .on_conflict_do_nothing(index_elements=["user_id", "activity_date", "vocabulary_id"])
        .returning(DailyNewWordCredit.id)
    ).first()
    if inserted is None:
        return CreditResult(False, trk.get_daily_goal_status(db, user, activity_date), None)

    activity = trk.increment_new_words(db, user, activity_date)
    status = trk.calculate_daily_goal(activity)
    streak = None
    if status.is_completed and not activity.goal_completed:
        activity.goal_completed = True
        activity.goal_completed_at = _now()
        streak = trk.update_streak(db, user.id, activity_date)
    return CreditResult(True, status, streak)


# ------------------------------------------------------------------ ghi nhận câu trả lời
def submit_record(db: Session, user: Any, session_id: UUID, data: AnswerIn) -> RecordOut:
    existing = _find_record(db, user.id, data.client_request_id)
    if existing is not None:
        return _replay(db, user, existing)

    try:
        out = _submit_record_tx(db, user, session_id, data)
        db.commit()
        return out
    except IntegrityError:
        db.rollback()
        existing = _find_record(db, user.id, data.client_request_id)  # request song song cùng id
        if existing is not None:
            return _replay(db, user, existing)
        raise
    except BaseException:
        db.rollback()
        raise


def _submit_record_tx(db: Session, user: Any, session_id: UUID, data: AnswerIn) -> RecordOut:
    session = _get_session(db, user.id, session_id)
    if session.session_type != SessionType.LEARN:
        raise ConflictError("Đây không phải phiên học từ mới")
    if session.status != SessionStatus.IN_PROGRESS:
        raise ConflictError("Phiên học đã kết thúc")
    if str(data.vocabulary_id) not in session.vocabulary_ids:
        raise ValidationFailed("Từ không thuộc phiên học này")

    now = _now()
    today = trk.local_date(user.timezone, now)
    vocab = get_owned_vocab(db, user.id, data.vocabulary_id)
    content = qg.build_word_content(vocab, data.sense_id)
    try:
        ev = qg.evaluate(content, data.quiz_type, data.answer, data.rating)
    except ValueError as exc:
        raise ValidationFailed(str(exc)) from exc

    progress = get_or_create_progress(db, user.id, vocab.id, lock=True)
    if progress.status == VocabStatus.ARCHIVED:
        raise ConflictError("Từ đã được lưu trữ")

    # "status = New trước phiên học" <=> phiên này là phiên đầu tiên chạm vào từ.
    is_first_touch = progress.first_session_id is None and progress.reps == 0
    if is_first_touch:
        progress.first_session_id = session.id
        progress.first_learned_at = now
        card = get_scheduler().review(card_from_progress(progress), ev.rating, now)
        apply_card_to_progress(progress, card)
    belongs_to_this_session = progress.first_session_id == session.id

    progress.correct_count += int(ev.is_correct)
    progress.wrong_count += int(not ev.is_correct)
    progress.consecutive_correct = progress.consecutive_correct + 1 if ev.is_correct else 0
    refresh_status(progress, now)

    record = StudyRecord(
        user_id=user.id, vocabulary_id=vocab.id, sense_id=content.sense_id, session_id=session.id,
        record_kind=RecordKind.LEARN, quiz_type=QuizType(data.quiz_type), is_correct=ev.is_correct,
        rating=int(ev.rating), response_time_ms=data.response_time_ms, is_new_word=is_first_touch,
        client_request_id=data.client_request_id, activity_date=today, answered_at=now)
    db.add(record)
    db.flush()

    trk.record_answer(db, user, today, is_correct=ev.is_correct, response_time_ms=data.response_time_ms)

    # Kiểm tra ghi nhớ hợp lệ: trả lời đúng; flashcard phải tự đánh giá >= Good.
    valid_check = ev.is_correct and (data.quiz_type != QuizType.FLASHCARD or ev.rating >= Rating.GOOD)

    credited = False
    streak_current: int | None = None
    newly: list = []
    if belongs_to_this_session and valid_check:
        res = credit_new_word(db, user, vocab.id, record, today)
        credited, goal = res.credited, res.status
        events: set[str] = set()
        ctx: dict[str, Any] = {}
        if credited:
            events.add("word_learned")
        if res.streak is not None:
            events.add("streak_updated")
            streak_current = ctx["current_streak"] = res.streak.current_streak
        newly = ach.check_and_unlock(db, user.id, events, ctx)
    else:
        goal = trk.get_daily_goal_status(db, user, today)

    return RecordOut(
        record_id=record.id, is_correct=ev.is_correct, correct_answer=ev.correct_answer, rating=int(ev.rating),
        credited_new_word=credited, status=progress.status, next_due_at=progress.due_at, goal=goal,
        streak_current=streak_current, newly_unlocked=newly)


def _replay(db: Session, user: Any, record: StudyRecord) -> RecordOut:
    """Request gửi lại cùng client_request_id: trả kết quả đã ghi, không ghi thêm."""
    progress = db.scalar(select(Progress).where(
        Progress.user_id == user.id, Progress.vocabulary_id == record.vocabulary_id))
    credited = db.scalar(select(func.count()).select_from(DailyNewWordCredit)
                         .where(DailyNewWordCredit.study_record_id == record.id)) or 0
    return RecordOut(
        record_id=record.id, duplicate=True, is_correct=record.is_correct, correct_answer=None,
        rating=record.rating, credited_new_word=bool(credited),
        status=progress.status if progress else VocabStatus.NEW,
        next_due_at=progress.due_at if progress else None,
        goal=trk.get_daily_goal_status(db, user, record.activity_date))


# ------------------------------------------------------------------ kết thúc phiên
def complete_session(db: Session, user: Any, session_id: UUID) -> SessionSummaryOut:
    try:
        session = _get_session(db, user.id, session_id)
        if session.session_type != SessionType.LEARN:
            raise NotFoundError("Không tìm thấy phiên học")
        if session.status == SessionStatus.IN_PROGRESS:
            session.status = SessionStatus.COMPLETED
            session.completed_at = _now()

        total, correct = db.execute(
            select(func.count(), func.count().filter(StudyRecord.is_correct.is_(True)))
            .where(StudyRecord.session_id == session.id)).one()
        credited = db.scalar(
            select(func.count()).select_from(DailyNewWordCredit)
            .join(StudyRecord, StudyRecord.id == DailyNewWordCredit.study_record_id)
            .where(StudyRecord.session_id == session.id)) or 0
        out = SessionSummaryOut(
            session_id=session.id, status=session.status, total_answers=total, correct_answers=correct,
            accuracy=round(correct / total, 4) if total else None, new_words_credited=credited,
            goal=trk.get_daily_goal_status(db, user, session.activity_date))
        db.commit()
        return out
    except BaseException:
        db.rollback()
        raise