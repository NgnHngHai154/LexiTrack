import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from sqlalchemy import case, delete, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.utils import normalize_word, utcnow
from app.modules.auth.models import User
from app.modules.collection.models import Collection, CollectionVocabulary
from app.modules.learning.models import UserVocabularyProgress
from app.modules.vocabulary.models import (
    CEFR_LEVELS,
    DictionarySource,
    Topic,
    Vocabulary,
    VocabularyCollocation,
    VocabularyPronunciation,
    VocabularyRelation,
    VocabularySense,
)
from app.modules.vocabulary.schemas import (
    SenseIn,
    SourceIn,
    TopicCreate,
    TopicOut,
    VocabularyCreate,
    VocabularyListItem,
    VocabularyOut,
    VocabularyUpdate,
    Page,
)

AI_PROVIDERS = {"gpt", "openai", "gemini"}
# Sense fields whose provenance is tracked; editing one marks its sources `user_edited`.
TRACKED_FIELDS = (
    "part_of_speech",
    "meaning_vi",
    "definition_en",
    "cefr_level",
    "example_en",
    "example_vi",
)
SORTS = {"created_at", "-created_at", "word", "-word", "difficulty", "-difficulty"}


@dataclass
class VocabularyFilters:
    q: str | None = None
    cefr: str | None = None
    pos: str | None = None
    difficulty_level: str | None = None
    status: str | None = None
    topic_id: uuid.UUID | None = None
    collection_id: uuid.UUID | None = None
    is_favorite: bool | None = None
    sort: str = "-created_at"
    page: int = 1
    page_size: int = 20


def _detail_options():
    sense = selectinload(Vocabulary.senses)
    return (
        sense.selectinload(VocabularySense.pronunciations),
        sense.selectinload(VocabularySense.relations),
        sense.selectinload(VocabularySense.collocations),
        sense.selectinload(VocabularySense.sources),
        selectinload(Vocabulary.topics),
        selectinload(Vocabulary.progress),
    )


class VocabularyService:
    def __init__(self, db: Session, user: User) -> None:
        self.db = db
        self.user_id = user.id

    # ================================================================= reads
    def get(self, vocabulary_id: uuid.UUID) -> VocabularyOut:
        return self._to_out(self._load(vocabulary_id))

    def list_vocabularies(self, f: VocabularyFilters) -> Page[VocabularyListItem]:
        if f.sort not in SORTS:
            raise BadRequestError(f"sort must be one of {sorted(SORTS)}", "INVALID_SORT")

        stmt = select(Vocabulary).where(Vocabulary.user_id == self.user_id)

        if f.q:
            needle = f.q.strip()
            stmt = stmt.where(
                Vocabulary.normalized_word.contains(normalize_word(needle), autoescape=True)
                | exists().where(
                    VocabularySense.vocabulary_id == Vocabulary.id,
                    VocabularySense.meaning_vi.icontains(needle, autoescape=True),
                )
            )

        # cefr / pos / difficulty must match the SAME sense, so they share one EXISTS.
        sense_conditions = []
        if f.cefr:
            if f.cefr not in CEFR_LEVELS:
                raise BadRequestError("Invalid CEFR level", "INVALID_CEFR")
            sense_conditions.append(VocabularySense.cefr_level == f.cefr)
        if f.pos:
            sense_conditions.append(func.lower(VocabularySense.part_of_speech) == f.pos.lower())
        if f.difficulty_level:
            sense_conditions.append(VocabularySense.difficulty_level == f.difficulty_level)
        if sense_conditions:
            stmt = stmt.where(
                exists().where(VocabularySense.vocabulary_id == Vocabulary.id, *sense_conditions)
            )

        if f.status:
            stmt = stmt.where(Vocabulary.progress.has(UserVocabularyProgress.status == f.status))
        if f.topic_id:
            stmt = stmt.where(Vocabulary.topics.any(Topic.id == f.topic_id))
        if f.collection_id:
            stmt = stmt.where(
                exists().where(
                    CollectionVocabulary.vocabulary_id == Vocabulary.id,
                    CollectionVocabulary.collection_id == f.collection_id,
                )
            )
        if f.is_favorite is not None:
            stmt = stmt.where(Vocabulary.is_favorite.is_(f.is_favorite))

        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        stmt = stmt.order_by(*self._order_by(f.sort))
        stmt = stmt.limit(f.page_size).offset((f.page - 1) * f.page_size)
        rows = self.db.scalars(stmt.execution_options(populate_existing=True)).all()
        return Page[VocabularyListItem](
            items=[self._to_list_item(v) for v in rows],
            total=total,
            page=f.page,
            page_size=f.page_size,
        )

    # ================================================================= writes
    def create(self, data: VocabularyCreate) -> VocabularyOut:
        normalized = normalize_word(data.word)
        existing_id = self.db.scalar(
            select(Vocabulary.id).where(
                Vocabulary.user_id == self.user_id, Vocabulary.normalized_word == normalized
            )
        )
        if existing_id is not None:
            raise self._exists_error(existing_id)

        topics = self._resolve_topics(data.topic_ids)
        collection_ids = self._validate_collections(data.collection_ids)

        now = utcnow()
        vocab = Vocabulary(
            user_id=self.user_id,
            word=data.word,
            normalized_word=normalized,
            source=data.source,
            notes=data.notes,
            is_favorite=data.is_favorite,
            topics=topics,
        )
        vocab.progress = UserVocabularyProgress(user_id=self.user_id, status="New")
        for position, sense_in in enumerate(data.senses):
            vocab.senses.append(self._build_sense(sense_in, position, now))

        self.db.add(vocab)
        try:
            self.db.flush()
            for cid in collection_ids:
                self.db.add(CollectionVocabulary(collection_id=cid, vocabulary_id=vocab.id))
            self.db.commit()
        except IntegrityError as exc:  # lost a race against a concurrent save of the same word
            self.db.rollback()
            existing_id = self.db.scalar(
                select(Vocabulary.id).where(
                    Vocabulary.user_id == self.user_id, Vocabulary.normalized_word == normalized
                )
            )
            if existing_id is not None:
                raise self._exists_error(existing_id) from exc
            raise
        return self.get(vocab.id)

    def update(self, vocabulary_id: uuid.UUID, data: VocabularyUpdate) -> VocabularyOut:
        vocab = self._load(vocabulary_id)
        fields = data.model_fields_set
        now = utcnow()

        if "word" in fields and data.word is not None:
            normalized = normalize_word(data.word)
            if normalized != vocab.normalized_word:
                clash = self.db.scalar(
                    select(Vocabulary.id).where(
                        Vocabulary.user_id == self.user_id,
                        Vocabulary.normalized_word == normalized,
                        Vocabulary.id != vocab.id,
                    )
                )
                if clash is not None:
                    raise self._exists_error(clash)
                vocab.normalized_word = normalized
            vocab.word = data.word
        if "source" in fields:
            vocab.source = data.source
        if "notes" in fields:
            vocab.notes = data.notes
        if "is_favorite" in fields and data.is_favorite is not None:
            vocab.is_favorite = data.is_favorite
        if data.senses is not None:
            self._sync_senses(vocab, data.senses, now)

        vocab.updated_at = now
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Vocabulary was modified concurrently", "CONFLICT") from exc
        return self.get(vocab.id)

    def delete(self, vocabulary_id: uuid.UUID) -> None:
        vocab = self._load(vocabulary_id)
        # collection_vocabularies has no ORM relationship here; clear the links explicitly.
        self.db.execute(
            delete(CollectionVocabulary).where(CollectionVocabulary.vocabulary_id == vocab.id)
        )
        self.db.delete(vocab)
        self.db.commit()

    def set_favorite(self, vocabulary_id: uuid.UUID, is_favorite: bool) -> VocabularyOut:
        vocab = self._load(vocabulary_id)
        vocab.is_favorite = is_favorite
        vocab.updated_at = utcnow()
        self.db.commit()
        return self.get(vocab.id)

    def set_topics(self, vocabulary_id: uuid.UUID, topic_ids: Sequence[uuid.UUID]) -> VocabularyOut:
        vocab = self._load(vocabulary_id)
        vocab.topics = self._resolve_topics(topic_ids)
        vocab.updated_at = utcnow()
        self.db.commit()
        return self.get(vocab.id)

    # ================================================================= topics
    def list_topics(self) -> list[TopicOut]:
        rows = self.db.scalars(
            select(Topic)
            .where((Topic.user_id == self.user_id) | Topic.user_id.is_(None))
            .order_by(func.lower(Topic.name))
        ).all()
        return [TopicOut.model_validate(t) for t in rows]

    def create_topic(self, data: TopicCreate) -> TopicOut:
        clash = self.db.scalar(
            select(Topic.id).where(
                func.lower(Topic.name) == data.name.lower(),
                (Topic.user_id == self.user_id) | Topic.user_id.is_(None),
            )
        )
        if clash is not None:
            raise ConflictError("Topic already exists", "TOPIC_EXISTS", {"existing_id": str(clash)})
        topic = Topic(user_id=self.user_id, name=data.name)
        self.db.add(topic)
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Topic already exists", "TOPIC_EXISTS") from exc
        return TopicOut.model_validate(topic)

    # ================================================================= internals
    def _load(self, vocabulary_id: uuid.UUID) -> Vocabulary:
        stmt = (
            select(Vocabulary)
            .where(Vocabulary.id == vocabulary_id, Vocabulary.user_id == self.user_id)
            .options(*_detail_options())
            .execution_options(populate_existing=True)
        )
        vocab = self.db.scalars(stmt).first()
        if vocab is None:  # other users' rows are indistinguishable from missing ones
            raise NotFoundError("Vocabulary not found", "VOCABULARY_NOT_FOUND")
        return vocab

    @staticmethod
    def _exists_error(existing_id: uuid.UUID) -> ConflictError:
        return ConflictError(
            "This word is already in your vocabulary. Update it or add it to another collection.",
            "VOCABULARY_EXISTS",
            {"existing_id": str(existing_id)},
        )

    def _resolve_topics(self, topic_ids: Iterable[uuid.UUID]) -> list[Topic]:
        ids = list(dict.fromkeys(topic_ids))
        if not ids:
            return []
        rows = self.db.scalars(
            select(Topic).where(
                Topic.id.in_(ids), (Topic.user_id == self.user_id) | Topic.user_id.is_(None)
            )
        ).all()
        if len(rows) != len(ids):
            raise BadRequestError("One or more topics do not exist", "TOPIC_NOT_FOUND")
        return list(rows)

    def _validate_collections(self, collection_ids: Iterable[uuid.UUID]) -> list[uuid.UUID]:
        ids = list(dict.fromkeys(collection_ids))
        if not ids:
            return []
        found = self.db.scalars(
            select(Collection.id).where(Collection.id.in_(ids), Collection.user_id == self.user_id)
        ).all()
        if len(found) != len(ids):
            raise BadRequestError("One or more collections do not exist", "COLLECTION_NOT_FOUND")
        return ids

    # ---- senses --------------------------------------------------------
    def _build_sense(self, data: SenseIn, position: int, now) -> VocabularySense:
        sense = VocabularySense(position=position)
        for name in TRACKED_FIELDS + ("difficulty_level",):
            setattr(sense, name, getattr(data, name))
        self._replace_children(sense, data, now)
        return sense

    def _replace_children(self, sense: VocabularySense, data: SenseIn, now) -> None:
        sense.pronunciations = [
            VocabularyPronunciation(**p.model_dump()) for p in data.pronunciations
        ]
        sense.relations = [VocabularyRelation(**r.model_dump()) for r in data.relations]
        sense.collocations = [VocabularyCollocation(**c.model_dump()) for c in data.collocations]
        sense.sources = [self._build_source(s, now) for s in data.sources]

    @staticmethod
    def _build_source(src: SourceIn, now) -> DictionarySource:
        provider = src.provider.strip().lower()
        is_ai = src.is_ai_generated or src.source_type == "ai" or provider in AI_PROVIDERS
        status = src.verification_status
        if is_ai and status == "verified":
            status = "unverified"  # AI output is never "verified" just because a client says so
        return DictionarySource(
            provider=provider,
            source_type="ai" if is_ai else src.source_type,
            field_name=src.field_name,
            source_url=src.source_url,
            is_ai_generated=is_ai,
            verification_status=status,
            fetched_at=now,
            updated_at=now,
        )

    def _sync_senses(self, vocab: Vocabulary, incoming: list[SenseIn], now) -> None:
        existing = {s.id: s for s in vocab.senses}
        result: list[VocabularySense] = []
        for position, data in enumerate(incoming):
            if data.id is None:
                result.append(self._build_sense(data, position, now))
                continue
            sense = existing.pop(data.id, None)
            if sense is None:
                raise BadRequestError(f"Sense {data.id} does not belong to this word", "SENSE_NOT_FOUND")

            changed = {n for n in TRACKED_FIELDS if getattr(sense, n) != getattr(data, n)}
            for name in TRACKED_FIELDS + ("difficulty_level",):
                setattr(sense, name, getattr(data, name))
            sense.position = position

            sense.pronunciations = [
                VocabularyPronunciation(**p.model_dump()) for p in data.pronunciations
            ]
            sense.relations = [VocabularyRelation(**r.model_dump()) for r in data.relations]
            sense.collocations = [
                VocabularyCollocation(**c.model_dump()) for c in data.collocations
            ]
            if data.sources:  # omitted sources = keep existing provenance
                sense.sources = [self._build_source(s, now) for s in data.sources]
            self._mark_user_edited(sense, changed, now)
            result.append(sense)

        # Anything left in `existing` was dropped by the client; delete-orphan removes it.
        vocab.senses = result

    @staticmethod
    def _mark_user_edited(sense: VocabularySense, changed: set[str], now) -> None:
        for field in changed:
            matching = [s for s in sense.sources if s.field_name == field]
            if matching:
                for src in matching:
                    src.verification_status = "user_edited"
                    src.updated_at = now
            else:
                sense.sources.append(
                    DictionarySource(
                        provider="user",
                        source_type="user",
                        field_name=field,
                        is_ai_generated=False,
                        verification_status="user_edited",
                        fetched_at=now,
                        updated_at=now,
                    )
                )

    # ---- listing / serialisation ---------------------------------------
    @staticmethod
    def _order_by(sort: str):
        desc = sort.startswith("-")
        key = sort.lstrip("-")
        if key == "word":
            column = Vocabulary.normalized_word
        elif key == "difficulty":
            rank = case(
                (VocabularySense.difficulty_level == "easy", 1),
                (VocabularySense.difficulty_level == "medium", 2),
                (VocabularySense.difficulty_level == "hard", 3),
                else_=0,
            )
            column = (
                select(func.coalesce(func.max(rank), 0))
                .where(VocabularySense.vocabulary_id == Vocabulary.id)
                .correlate(Vocabulary)
                .scalar_subquery()
            )
        else:
            column = Vocabulary.created_at
        return (column.desc() if desc else column.asc(), Vocabulary.id)

    def _collection_ids(self, vocabulary_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[uuid.UUID]]:
        if not vocabulary_ids:
            return {}
        rows = self.db.execute(
            select(CollectionVocabulary.vocabulary_id, CollectionVocabulary.collection_id)
            .join(Collection, Collection.id == CollectionVocabulary.collection_id)
            .where(
                CollectionVocabulary.vocabulary_id.in_(vocabulary_ids),
                Collection.user_id == self.user_id,
            )
        ).all()
        result: dict[uuid.UUID, list[uuid.UUID]] = {}
        for vid, cid in rows:
            result.setdefault(vid, []).append(cid)
        return result

    def _to_out(self, vocab: Vocabulary) -> VocabularyOut:
        out = VocabularyOut.model_validate(vocab)
        if vocab.progress is not None:
            out.status = vocab.progress.status  # type: ignore[assignment]
            out.next_review_at = vocab.progress.next_review_at
        out.collection_ids = self._collection_ids([vocab.id]).get(vocab.id, [])
        return out

    @staticmethod
    def _to_list_item(vocab: Vocabulary) -> VocabularyListItem:
        meaning = next((s.meaning_vi for s in vocab.senses if s.meaning_vi), None)
        levels = [s.cefr_level for s in vocab.senses if s.cefr_level]
        difficulties = [s.difficulty_level for s in vocab.senses if s.difficulty_level]
        order = ("easy", "medium", "hard")
        pos = list(dict.fromkeys(s.part_of_speech for s in vocab.senses if s.part_of_speech))
        return VocabularyListItem(
            id=vocab.id,
            word=vocab.word,
            is_favorite=vocab.is_favorite,
            status=vocab.progress.status if vocab.progress else "New",
            parts_of_speech=pos,
            meaning_vi=meaning,
            cefr_level=min(levels, key=CEFR_LEVELS.index) if levels else None,
            difficulty_level=max(difficulties, key=order.index) if difficulties else None,
            topics=[TopicOut.model_validate(t) for t in vocab.topics],
            created_at=vocab.created_at,
        )