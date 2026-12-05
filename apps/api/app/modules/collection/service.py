import uuid
from collections.abc import Iterable, Sequence

from sqlalchemy import and_, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.modules.auth.models import User
from app.modules.collection.models import Collection, CollectionVocabulary
from app.modules.collection.schemas import (
    AddWordsResult,
    CollectionCreate,
    CollectionOut,
    CollectionUpdate,
    MoveWordsResult,
    VocabularyCollectionsOut,
)
from app.modules.learning.models import UserVocabularyProgress
from app.modules.vocabulary.models import LEARNING_STATUSES, Vocabulary


class CollectionService:
    def __init__(self, db: Session, user: User) -> None:
        self.db = db
        self.user_id = user.id

    # ================================================================= collections
    def list_collections(self) -> list[CollectionOut]:
        rows = self.db.scalars(
            select(Collection)
            .where(Collection.user_id == self.user_id)
            .order_by(Collection.created_at, Collection.id)
        ).all()
        stats = self._stats([c.id for c in rows])
        return [self._to_out(c, stats.get(c.id)) for c in rows]

    def get(self, collection_id: uuid.UUID) -> CollectionOut:
        collection = self._get_owned(collection_id)
        return self._to_out(collection, self._stats([collection.id]).get(collection.id))

    def create(self, data: CollectionCreate) -> CollectionOut:
        self._ensure_name_free(data.name)
        collection = Collection(
            user_id=self.user_id,
            name=data.name,
            description=data.description,
            color=data.color,
            icon=data.icon,
        )
        self.db.add(collection)
        self._commit_or_name_conflict()
        return self._to_out(collection, None)

    def update(self, collection_id: uuid.UUID, data: CollectionUpdate) -> CollectionOut:
        collection = self._get_owned(collection_id)
        fields = data.model_fields_set
        if "name" in fields and data.name is not None and data.name != collection.name:
            self._ensure_name_free(data.name, exclude_id=collection.id)
            collection.name = data.name
        for field in ("description", "color", "icon"):
            if field in fields:
                setattr(collection, field, getattr(data, field))
        self._commit_or_name_conflict()
        return self._to_out(collection, self._stats([collection.id]).get(collection.id))

    def delete(self, collection_id: uuid.UUID) -> None:
        """Deletes the collection only; the words themselves stay in the user's vocabulary."""
        collection = self._get_owned(collection_id)
        self.db.execute(
            delete(CollectionVocabulary).where(CollectionVocabulary.collection_id == collection.id)
        )
        self.db.delete(collection)
        self.db.commit()

    # ================================================================= membership
    def add_words(self, collection_id: uuid.UUID, vocabulary_ids: Sequence[uuid.UUID]) -> AddWordsResult:
        collection = self._get_owned(collection_id)
        ids = self._owned_vocabulary_ids(vocabulary_ids)
        present = self._present(collection.id, ids)
        missing = [vid for vid in ids if vid not in present]
        for vid in missing:
            self.db.add(CollectionVocabulary(collection_id=collection.id, vocabulary_id=vid))
        self._commit_or_retry()
        return AddWordsResult(added=len(missing), already_present=len(present))

    def remove_word(self, collection_id: uuid.UUID, vocabulary_id: uuid.UUID) -> None:
        collection = self._get_owned(collection_id)
        result = self.db.execute(
            delete(CollectionVocabulary).where(
                CollectionVocabulary.collection_id == collection.id,
                CollectionVocabulary.vocabulary_id == vocabulary_id,
            )
        )
        if result.rowcount == 0:
            raise NotFoundError("Word is not in this collection", "WORD_NOT_IN_COLLECTION")
        self.db.commit()

    def move_words(
        self,
        source_id: uuid.UUID,
        vocabulary_ids: Sequence[uuid.UUID],
        target_id: uuid.UUID,
    ) -> MoveWordsResult:
        if source_id == target_id:
            raise BadRequestError("Source and target collections are the same", "SAME_COLLECTION")
        source = self._get_owned(source_id)
        target = self._get_owned(target_id)
        ids = self._owned_vocabulary_ids(vocabulary_ids)

        in_source = self._present(source.id, ids)
        already_in_target = self._present(target.id, list(in_source))
        for vid in in_source:
            if vid not in already_in_target:
                self.db.add(CollectionVocabulary(collection_id=target.id, vocabulary_id=vid))
        if in_source:
            self.db.execute(
                delete(CollectionVocabulary).where(
                    CollectionVocabulary.collection_id == source.id,
                    CollectionVocabulary.vocabulary_id.in_(in_source),
                )
            )
        self._commit_or_retry()
        return MoveWordsResult(moved=len(in_source), skipped=[v for v in ids if v not in in_source])

    def add_vocabulary_to_collections(
        self, vocabulary_id: uuid.UUID, collection_ids: Sequence[uuid.UUID]
    ) -> VocabularyCollectionsOut:
        """Adds one word to several collections at once (additive; never removes links)."""
        self._owned_vocabulary_ids([vocabulary_id])
        wanted = list(dict.fromkeys(collection_ids))
        owned = set(
            self.db.scalars(
                select(Collection.id).where(
                    Collection.id.in_(wanted), Collection.user_id == self.user_id
                )
            ).all()
        )
        if len(owned) != len(wanted):
            raise NotFoundError("One or more collections not found", "COLLECTION_NOT_FOUND")

        current = set(
            self.db.scalars(
                select(CollectionVocabulary.collection_id).where(
                    CollectionVocabulary.vocabulary_id == vocabulary_id,
                    CollectionVocabulary.collection_id.in_(wanted),
                )
            ).all()
        )
        for cid in wanted:
            if cid not in current:
                self.db.add(CollectionVocabulary(collection_id=cid, vocabulary_id=vocabulary_id))
        self._commit_or_retry()

        all_ids = self.db.scalars(
            select(CollectionVocabulary.collection_id)
            .join(Collection, Collection.id == CollectionVocabulary.collection_id)
            .where(
                CollectionVocabulary.vocabulary_id == vocabulary_id,
                Collection.user_id == self.user_id,
            )
        ).all()
        return VocabularyCollectionsOut(vocabulary_id=vocabulary_id, collection_ids=list(all_ids))

    # ================================================================= internals
    def _get_owned(self, collection_id: uuid.UUID) -> Collection:
        collection = self.db.scalars(
            select(Collection).where(
                Collection.id == collection_id, Collection.user_id == self.user_id
            )
        ).first()
        if collection is None:
            raise NotFoundError("Collection not found", "COLLECTION_NOT_FOUND")
        return collection

    def _owned_vocabulary_ids(self, vocabulary_ids: Iterable[uuid.UUID]) -> list[uuid.UUID]:
        ids = list(dict.fromkeys(vocabulary_ids))
        found = set(
            self.db.scalars(
                select(Vocabulary.id).where(
                    Vocabulary.id.in_(ids), Vocabulary.user_id == self.user_id
                )
            ).all()
        )
        if len(found) != len(ids):
            raise NotFoundError("One or more words not found", "VOCABULARY_NOT_FOUND")
        return ids

    def _present(self, collection_id: uuid.UUID, vocabulary_ids: Sequence[uuid.UUID]) -> set[uuid.UUID]:
        if not vocabulary_ids:
            return set()
        return set(
            self.db.scalars(
                select(CollectionVocabulary.vocabulary_id).where(
                    CollectionVocabulary.collection_id == collection_id,
                    CollectionVocabulary.vocabulary_id.in_(vocabulary_ids),
                )
            ).all()
        )

    def _ensure_name_free(self, name: str, exclude_id: uuid.UUID | None = None) -> None:
        stmt = select(Collection.id).where(
            Collection.user_id == self.user_id, Collection.name == name
        )
        if exclude_id is not None:
            stmt = stmt.where(Collection.id != exclude_id)
        if self.db.scalar(stmt) is not None:
            raise ConflictError("You already have a collection with this name", "COLLECTION_EXISTS")

    def _commit_or_name_conflict(self) -> None:
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "You already have a collection with this name", "COLLECTION_EXISTS"
            ) from exc

    def _commit_or_retry(self) -> None:
        try:
            self.db.commit()
        except IntegrityError as exc:  # concurrent request inserted the same link
            self.db.rollback()
            raise ConflictError("Concurrent modification, please retry", "CONCURRENT_UPDATE") from exc

    def _stats(self, collection_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, dict[str, int]]:
        """{collection_id: {status: count}} in a single grouped query."""
        if not collection_ids:
            return {}
        status = func.coalesce(UserVocabularyProgress.status, "New")
        rows = self.db.execute(
            select(CollectionVocabulary.collection_id, status, func.count())
            .select_from(CollectionVocabulary)
            .outerjoin(
                UserVocabularyProgress,
                and_(
                    UserVocabularyProgress.vocabulary_id == CollectionVocabulary.vocabulary_id,
                    UserVocabularyProgress.user_id == self.user_id,
                ),
            )
            .where(CollectionVocabulary.collection_id.in_(collection_ids))
            .group_by(CollectionVocabulary.collection_id, status)
        ).all()
        result: dict[uuid.UUID, dict[str, int]] = {}
        for collection_id, status_name, count in rows:
            result.setdefault(collection_id, {})[status_name] = count
        return result

    @staticmethod
    def _to_out(collection: Collection, counts: dict[str, int] | None) -> CollectionOut:
        status_counts = {s: 0 for s in LEARNING_STATUSES}
        status_counts.update(counts or {})
        total = sum(status_counts.values())
        active = total - status_counts["Archived"]
        mastered = status_counts["Mastered"]
        return CollectionOut(
            id=collection.id,
            name=collection.name,
            description=collection.description,
            color=collection.color,
            icon=collection.icon,
            created_at=collection.created_at,
            word_count=total,
            status_counts=status_counts,
            mastered_count=mastered,
            progress=round(mastered / active, 4) if active > 0 else 0.0,
        )