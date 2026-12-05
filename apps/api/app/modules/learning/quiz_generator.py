"""Sinh câu hỏi và chấm đáp án cho 8 dạng bài (FR-017, study_records.quiz_type).

Server KHÔNG lưu câu hỏi: khi chấm, nội dung từ được dựng lại từ DB rồi so đáp án.
Vì vậy `QuizQuestion` gửi cho client không chứa đáp án đúng.

`build_word_content` là adapter duy nhất biết cấu trúc model của vocabulary;
nếu schema khác giả định, chỉ cần sửa hàm này.
"""
from __future__ import annotations

import random
import re
import unicodedata
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Sequence
from uuid import UUID

from app.modules.learning.models import QuizType
from app.modules.review.fsrs_scheduler import Rating


class InputKind(str, Enum):
    CHOICE = "choice"
    TEXT = "text"
    RATING = "rating"


@dataclass(frozen=True)
class WordContent:
    vocabulary_id: UUID
    sense_id: UUID | None
    word: str
    part_of_speech: str | None = None
    meaning_vi: str | None = None
    definition_en: str | None = None
    example_en: str | None = None
    example_vi: str | None = None
    audio_url: str | None = None
    ipa_uk: str | None = None
    ipa_us: str | None = None
    cefr_level: str | None = None


@dataclass
class QuizQuestion:
    quiz_type: QuizType
    vocabulary_id: UUID
    sense_id: UUID | None
    input_kind: InputKind
    prompt: str                      # câu hướng dẫn
    stimulus: str | None = None      # từ / câu / nghĩa cần hiển thị
    options: list[str] = field(default_factory=list)
    audio_url: str | None = None
    hint: str | None = None


@dataclass(frozen=True)
class Evaluation:
    is_correct: bool
    rating: Rating
    correct_answer: str | None


# ------------------------------------------------------------------ adapter
def build_word_content(vocab: Any, sense_id: UUID | None = None, *, include_example: bool = True) -> WordContent:
    senses = list(getattr(vocab, "senses", None) or [])
    sense = None
    if sense_id is not None:
        sense = next((s for s in senses if s.id == sense_id), None)
    if sense is None and senses:
        sense = senses[0]

    example = None
    if include_example and sense is not None:
        examples = list(getattr(sense, "examples", None) or [])
        example = examples[0] if examples else None

    def g(obj: Any, name: str) -> Any:
        return getattr(obj, name, None) if obj is not None else None

    return WordContent(
        vocabulary_id=vocab.id,
        sense_id=g(sense, "id"),
        word=vocab.word,
        part_of_speech=g(sense, "part_of_speech"),
        meaning_vi=g(sense, "meaning_vi"),
        definition_en=g(sense, "definition_en"),
        example_en=g(example, "example_en") or g(example, "sentence_en"),
        example_vi=g(example, "example_vi") or g(example, "translation_vi"),
        audio_url=g(vocab, "audio_url_us") or g(vocab, "audio_url_uk"),
        ipa_uk=g(vocab, "ipa_uk"),
        ipa_us=g(vocab, "ipa_us"),
        cefr_level=g(vocab, "cefr_level"),
    )


# ------------------------------------------------------------------ chuẩn hoá & blank
def normalize_text(s: str | None) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFC", s).casefold().strip()
    s = re.sub(r"\s+", " ", s)
    return s.strip(" .,!?;:\"'“”‘’")


def _blank_pattern(word: str) -> re.Pattern[str]:
    parts = [re.escape(p) for p in word.strip().split()]
    return re.compile(r"\b" + r"\s+".join(parts) + r"(?:s|es|ed|d|ing|ly)?\b", re.IGNORECASE)


def make_blank(sentence: str | None, word: str) -> tuple[str, str] | None:
    """Thay từ (kèm biến cách đơn giản) trong câu bằng chỗ trống. Trả (câu_có_blank, dạng_gốc_trong_câu)."""
    if not sentence or not word:
        return None
    m = _blank_pattern(word).search(sentence)
    if not m:
        return None
    return sentence[: m.start()] + "_____" + sentence[m.end():], m.group(0)


def _distractors(content: WordContent, pool: Sequence[WordContent], attr: str, k: int,
                 rng: random.Random | Any) -> list[str]:
    correct = normalize_text(getattr(content, attr))
    seen = {correct}
    shuffled = [c for c in pool if c.vocabulary_id != content.vocabulary_id]
    rng.shuffle(shuffled)
    shuffled.sort(key=lambda c: c.part_of_speech != content.part_of_speech)  # ưu tiên cùng từ loại
    out: list[str] = []
    for c in shuffled:
        val = getattr(c, attr)
        key = normalize_text(val)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(val)
        if len(out) == k:
            break
    return out


def _applicable(content: WordContent, qt: QuizType, pool: Sequence[WordContent]) -> bool:
    probe = random.Random(0)
    if qt == QuizType.FLASHCARD:
        return True
    if qt == QuizType.TYPE_WORD:
        return bool(content.meaning_vi or content.definition_en)
    if qt == QuizType.WORD_TO_MEANING:
        return bool(content.meaning_vi) and bool(_distractors(content, pool, "meaning_vi", 1, probe))
    if qt in (QuizType.MEANING_TO_WORD, QuizType.MULTIPLE_CHOICE):
        has_stimulus = bool(content.meaning_vi) if qt == QuizType.MEANING_TO_WORD else bool(
            content.definition_en or content.meaning_vi)
        return has_stimulus and bool(_distractors(content, pool, "word", 1, probe))
    if qt == QuizType.FILL_BLANK:
        return make_blank(content.example_en, content.word) is not None
    if qt == QuizType.COMPLETE_SENTENCE:
        return make_blank(content.example_en, content.word) is not None and bool(
            _distractors(content, pool, "word", 1, probe))
    if qt == QuizType.LISTEN_CHOOSE:
        return bool(content.audio_url) and bool(_distractors(content, pool, "word", 1, probe))
    return False


def resolve_quiz_type(content: WordContent, desired: QuizType, pool: Sequence[WordContent]) -> QuizType:
    """Nếu dạng bài mong muốn không đủ dữ liệu thì lùi về type_word, rồi flashcard."""
    for qt in (desired, QuizType.TYPE_WORD, QuizType.FLASHCARD):
        if _applicable(content, qt, pool):
            return qt
    return QuizType.FLASHCARD


def _options(correct: str, distractors: list[str], rng: Any) -> list[str]:
    opts = [correct, *distractors]
    rng.shuffle(opts)
    return opts


def _first_letter_hint(word: str) -> str:
    return f"Bắt đầu bằng '{word[0]}', {len(word.replace(' ', ''))} chữ cái"


# ------------------------------------------------------------------ sinh câu hỏi
def make_question(content: WordContent, quiz_type: QuizType, pool: Sequence[WordContent],
                  rng: random.Random | None = None, n_options: int = 4) -> QuizQuestion:
    rng = rng or random.Random()
    qt = resolve_quiz_type(content, quiz_type, pool)
    k = max(1, n_options - 1)
    base = dict(quiz_type=qt, vocabulary_id=content.vocabulary_id, sense_id=content.sense_id)

    if qt == QuizType.WORD_TO_MEANING:
        ds = _distractors(content, pool, "meaning_vi", k, rng)
        stimulus = content.word + (f" ({content.part_of_speech})" if content.part_of_speech else "")
        return QuizQuestion(**base, input_kind=InputKind.CHOICE, prompt="Chọn nghĩa đúng của từ",
                            stimulus=stimulus, options=_options(content.meaning_vi, ds, rng))

    if qt == QuizType.MEANING_TO_WORD:
        ds = _distractors(content, pool, "word", k, rng)
        return QuizQuestion(**base, input_kind=InputKind.CHOICE, prompt="Chọn từ tiếng Anh có nghĩa này",
                            stimulus=content.meaning_vi, options=_options(content.word, ds, rng))

    if qt == QuizType.MULTIPLE_CHOICE:
        ds = _distractors(content, pool, "word", k, rng)
        return QuizQuestion(**base, input_kind=InputKind.CHOICE, prompt="Từ nào khớp với định nghĩa sau?",
                            stimulus=content.definition_en or content.meaning_vi,
                            options=_options(content.word, ds, rng))

    if qt == QuizType.FILL_BLANK:
        blanked, _ = make_blank(content.example_en, content.word)  # type: ignore[misc]
        return QuizQuestion(**base, input_kind=InputKind.TEXT, prompt="Điền từ còn thiếu vào chỗ trống",
                            stimulus=blanked, hint=_first_letter_hint(content.word))

    if qt == QuizType.COMPLETE_SENTENCE:
        blanked, _ = make_blank(content.example_en, content.word)  # type: ignore[misc]
        ds = _distractors(content, pool, "word", k, rng)
        return QuizQuestion(**base, input_kind=InputKind.CHOICE, prompt="Chọn từ hoàn thành câu",
                            stimulus=blanked, options=_options(content.word, ds, rng))

    if qt == QuizType.LISTEN_CHOOSE:
        ds = _distractors(content, pool, "word", k, rng)
        return QuizQuestion(**base, input_kind=InputKind.CHOICE, prompt="Nghe và chọn từ bạn nghe được",
                            audio_url=content.audio_url, options=_options(content.word, ds, rng))

    if qt == QuizType.TYPE_WORD:
        return QuizQuestion(**base, input_kind=InputKind.TEXT, prompt="Gõ từ tiếng Anh tương ứng",
                            stimulus=content.meaning_vi or content.definition_en,
                            hint=_first_letter_hint(content.word))

    # FLASHCARD: người học tự đánh giá Again/Hard/Good/Easy
    return QuizQuestion(**base, input_kind=InputKind.RATING, prompt="Bạn có nhớ từ này không?",
                        stimulus=content.word, audio_url=content.audio_url)


# ------------------------------------------------------------------ lập kế hoạch
_STAGE1 = (QuizType.WORD_TO_MEANING, QuizType.MULTIPLE_CHOICE, QuizType.LISTEN_CHOOSE)
_STAGE2 = (QuizType.TYPE_WORD, QuizType.FILL_BLANK, QuizType.COMPLETE_SENTENCE)
_RECOGNITION = (QuizType.WORD_TO_MEANING, QuizType.MEANING_TO_WORD, QuizType.MULTIPLE_CHOICE,
                QuizType.LISTEN_CHOOSE, QuizType.COMPLETE_SENTENCE)
_ALL = tuple(QuizType)


def plan_learning_questions(content: WordContent, pool: Sequence[WordContent],
                            rng: random.Random | None = None) -> list[QuizQuestion]:
    """Từ mới: bước 1 nhận diện (dễ) -> bước 2 sản xuất (khó hơn). Câu đầu tiên quyết định lịch FSRS."""
    rng = rng or random.Random()
    q1 = make_question(content, rng.choice(_STAGE1), pool, rng)
    q2 = make_question(content, rng.choice(_STAGE2), pool, rng)
    return [q1] if q2.quiz_type == q1.quiz_type else [q1, q2]


def plan_review_question(content: WordContent, pool: Sequence[WordContent], rng: random.Random | None = None,
                         lapses: int = 0) -> QuizQuestion:
    """Ôn tập: từ hay quên được hỏi dạng nhận diện (dễ); còn lại chọn ngẫu nhiên mọi dạng."""
    rng = rng or random.Random()
    choices = _RECOGNITION if lapses >= 2 else _ALL
    return make_question(content, rng.choice(choices), pool, rng)


# ------------------------------------------------------------------ chấm đáp án
def accepted_answers(content: WordContent, quiz_type: QuizType) -> set[str]:
    if quiz_type == QuizType.WORD_TO_MEANING:
        return {normalize_text(content.meaning_vi)}
    accepted = {normalize_text(content.word)}
    if quiz_type in (QuizType.FILL_BLANK, QuizType.COMPLETE_SENTENCE):
        blank = make_blank(content.example_en, content.word)
        if blank:
            accepted.add(normalize_text(blank[1]))  # chấp nhận cả dạng biến cách trong câu
    return accepted


def evaluate(content: WordContent, quiz_type: QuizType, answer: str | None = None,
             rating: int | None = None) -> Evaluation:
    """Chấm bài. Trả rating hiệu lực cho FSRS:
    - Sai -> luôn Again.
    - Đúng -> dùng rating người học tự chọn nếu >= Hard, mặc định Good.
    - Flashcard: hoàn toàn theo rating tự đánh giá (Again = sai).
    """
    quiz_type = QuizType(quiz_type)
    if quiz_type == QuizType.FLASHCARD:
        if rating is None:
            raise ValueError("Flashcard cần rating (1-4)")
        r = Rating(rating)
        return Evaluation(r >= Rating.HARD, r, content.word)

    if answer is None or not answer.strip():
        raise ValueError("Thiếu đáp án")

    is_correct = normalize_text(answer) in accepted_answers(content, quiz_type)
    correct_display = content.meaning_vi if quiz_type == QuizType.WORD_TO_MEANING else content.word
    if not is_correct:
        return Evaluation(False, Rating.AGAIN, correct_display)
    effective = Rating(rating) if rating is not None and Rating(rating) >= Rating.HARD else Rating.GOOD
    return Evaluation(True, effective, correct_display)