"""Maps each provider's raw payload onto the unified schema and merges results.

Everything here is a pure function (no I/O) so it can be unit-tested with recorded payloads.
All accessors are defensive: providers omit fields freely, and missing data stays missing.
"""

import html
import re
from collections.abc import Sequence
from typing import Any

from app.modules.dictionary.schemas import (
    ExampleEntry,
    PronunciationEntry,
    SenseEntry,
    SourceRef,
    WordEntry,
)

MAX_SENSES_PER_POS = 3
MAX_SENSES_TOTAL = 12
MAX_EXAMPLES = 3
MAX_RELATED = 10

_WS = re.compile(r"\s+")
_AUDIO_ACCENT = re.compile(r"-(uk|us|au)\.(?:mp3|ogg|wav)", re.IGNORECASE)


# ----------------------------------------------------------------------- helpers
def clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = _WS.sub(" ", html.unescape(value)).strip()
    return value or None


def dedupe(values: Sequence[str | None], limit: int | None = None) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in values:
        v = clean_text(raw)
        if v and v.casefold() not in seen:
            seen.add(v.casefold())
            out.append(v)
            if limit is not None and len(out) >= limit:
                break
    return out


def normalize_pos(raw: Any) -> str | None:
    value = clean_text(raw)
    return value.lower() if value else None


def accent_from_hint(*hints: Any) -> str | None:
    """UK/US when a hint (audio filename, dialect name, locale) says so; otherwise None.
    We never guess an accent that the provider did not state."""
    for hint in hints:
        if not isinstance(hint, str):
            continue
        text = hint.lower()
        match = _AUDIO_ACCENT.search(text)
        if match:
            code = match.group(1)
            if code == "uk":
                return "UK"
            if code == "us":
                return "US"
            continue  # "au" (Australian) is not supported by the schema
        if "british" in text or text in {"en-gb", "en_gb", "gb", "uk"}:
            return "UK"
        if "american" in text or text in {"en-us", "en_us", "us"}:
            return "US"
    return None


def _src(
    provider: str,
    field: str,
    *,
    source_type: str = "dictionary",
    url: str | None = None,
    ai: bool = False,
) -> SourceRef:
    return SourceRef(
        provider=provider,
        field=field,
        source_type=source_type,  # type: ignore[arg-type]
        source_url=url,
        is_ai_generated=ai,
        verification_status="unverified",
    )


def _dedupe_pronunciations(items: Sequence[PronunciationEntry]) -> list[PronunciationEntry]:
    seen: set[tuple] = set()
    out: list[PronunciationEntry] = []
    for p in items:
        key = (p.accent, p.ipa, p.audio_url)
        if key not in seen and (p.ipa or p.audio_url):
            seen.add(key)
            out.append(p)
    return out


# ----------------------------------------------------------------------- Free Dictionary
def normalize_free_dictionary(payload: Any, word: str) -> WordEntry | None:
    """https://dictionaryapi.dev — a list of entries with phonetics[] and meanings[].
    Data derives from Wiktionary (CC BY-SA): each source ref carries the page URL for attribution."""
    if not isinstance(payload, list):
        return None
    provider = "free_dictionary"

    pronunciations: list[PronunciationEntry] = []
    senses: list[SenseEntry] = []
    headword = word

    for entry in payload:
        if not isinstance(entry, dict):
            continue
        headword = clean_text(entry.get("word")) or headword
        urls = entry.get("sourceUrls") or []
        page_url = urls[0] if urls and isinstance(urls[0], str) else None

        for ph in entry.get("phonetics") or []:
            if not isinstance(ph, dict):
                continue
            audio = clean_text(ph.get("audio"))
            ipa = clean_text(ph.get("text"))
            pronunciations.append(
                PronunciationEntry(accent=accent_from_hint(audio), ipa=ipa, audio_url=audio)
            )
        if clean_text(entry.get("phonetic")) and not pronunciations:
            pronunciations.append(PronunciationEntry(ipa=clean_text(entry["phonetic"])))

        for meaning in entry.get("meanings") or []:
            if not isinstance(meaning, dict):
                continue
            pos = normalize_pos(meaning.get("partOfSpeech"))
            meaning_syn = meaning.get("synonyms") or []
            meaning_ant = meaning.get("antonyms") or []

            for definition in (meaning.get("definitions") or [])[:MAX_SENSES_PER_POS]:
                if not isinstance(definition, dict):
                    continue
                text = clean_text(definition.get("definition"))
                if not text:
                    continue
                example = clean_text(definition.get("example"))
                synonyms = dedupe([*(definition.get("synonyms") or []), *meaning_syn], MAX_RELATED)
                antonyms = dedupe([*(definition.get("antonyms") or []), *meaning_ant], MAX_RELATED)

                sources = [
                    _src(provider, "definition_en", url=page_url),
                    _src(provider, "part_of_speech", url=page_url),
                ]
                if example:
                    sources.append(_src(provider, "example_en", url=page_url))
                if synonyms:
                    sources.append(_src(provider, "synonyms", url=page_url))
                if antonyms:
                    sources.append(_src(provider, "antonyms", url=page_url))

                senses.append(
                    SenseEntry(
                        part_of_speech=pos,
                        definition_en=text,
                        examples=[ExampleEntry(sentence=example)] if example else [],
                        synonyms=synonyms,
                        antonyms=antonyms,
                        sources=sources,
                    )
                )

    senses = senses[:MAX_SENSES_TOTAL]
    pronunciations = _dedupe_pronunciations(pronunciations)
    if pronunciations:
        for sense in senses:
            sense.pronunciations = [p.model_copy() for p in pronunciations]
            sense.sources.append(_src(provider, "pronunciation"))
    return WordEntry(word=headword, senses=senses) if senses else None


# ----------------------------------------------------------------------- Oxford
def normalize_oxford(payload: Any, word: str) -> WordEntry | None:
    """Oxford Dictionaries API v2 `/entries/{lang}/{word}`:
    results[].lexicalEntries[].entries[].senses[] (+ pronunciations at lexicalEntry/entry level).
    The basic plan has no CEFR levels or collocations, so those stay empty."""
    if not isinstance(payload, dict):
        return None
    provider = "oxford"
    headword = clean_text(payload.get("word")) or word
    senses: list[SenseEntry] = []

    for result in payload.get("results") or []:
        for lexical in result.get("lexicalEntries") or []:
            category = lexical.get("lexicalCategory") or {}
            pos = normalize_pos(category.get("text") if isinstance(category, dict) else None)

            prons: list[PronunciationEntry] = []
            for container in [lexical, *(lexical.get("entries") or [])]:
                for ph in container.get("pronunciations") or []:
                    if ph.get("phoneticNotation", "IPA") != "IPA":
                        continue
                    dialects = ph.get("dialects") or []
                    ipa = clean_text(ph.get("phoneticSpelling"))
                    audio = clean_text(ph.get("audioFile"))
                    prons.append(
                        PronunciationEntry(
                            accent=accent_from_hint(*dialects, audio),
                            ipa=f"/{ipa}/" if ipa and not ipa.startswith("/") else ipa,
                            audio_url=audio,
                        )
                    )
            prons = _dedupe_pronunciations(prons)

            taken = 0
            for entry in lexical.get("entries") or []:
                for sense in entry.get("senses") or []:
                    if taken >= MAX_SENSES_PER_POS or len(senses) >= MAX_SENSES_TOTAL:
                        break
                    definitions = sense.get("definitions") or sense.get("shortDefinitions") or []
                    definition = clean_text(definitions[0]) if definitions else None
                    if not definition:
                        continue
                    examples = dedupe([e.get("text") for e in sense.get("examples") or []], MAX_EXAMPLES)
                    synonyms = dedupe([s.get("text") for s in sense.get("synonyms") or []], MAX_RELATED)
                    antonyms = dedupe([a.get("text") for a in sense.get("antonyms") or []], MAX_RELATED)

                    refs = [_src(provider, "definition_en"), _src(provider, "part_of_speech")]
                    if examples:
                        refs.append(_src(provider, "example_en"))
                    if synonyms:
                        refs.append(_src(provider, "synonyms"))
                    if antonyms:
                        refs.append(_src(provider, "antonyms"))
                    if prons:
                        refs.append(_src(provider, "pronunciation"))

                    senses.append(
                        SenseEntry(
                            part_of_speech=pos,
                            definition_en=definition,
                            pronunciations=[p.model_copy() for p in prons],
                            examples=[ExampleEntry(sentence=e) for e in examples],
                            synonyms=synonyms,
                            antonyms=antonyms,
                            sources=refs,
                        )
                    )
                    taken += 1

    return WordEntry(word=headword, senses=senses) if senses else None


# ----------------------------------------------------------------------- Google Translate
def normalize_google(payload: Any, word: str) -> WordEntry | None:
    """Cloud Translation v2: {"data": {"translations": [{"translatedText": "..."}]}}."""
    if not isinstance(payload, dict):
        return None
    translations = (payload.get("data") or {}).get("translations") or []
    text = clean_text(translations[0].get("translatedText")) if translations else None
    if not text:
        return None
    ref = _src("google", "meaning_vi", source_type="translation")
    return WordEntry(
        word=word,
        translation_vi=text,
        senses=[SenseEntry(meaning_vi=text, sources=[ref])],
    )


# ----------------------------------------------------------------------- merge
def merge_entries(items: Sequence[tuple[str, WordEntry]]) -> WordEntry | None:
    """Combine provider entries given in priority order (dictionaries, then translation, then AI).

    * Senses come from the first entry that has definitions (else the first with any senses).
    * Pronunciations missing on the base are filled from the other providers' pooled data.
    * The Vietnamese translation is attached to a sense ONLY when the base has exactly one sense;
      with several senses a single translated string cannot be aligned to a particular one, so it
      stays on `translation_vi` for the user to place.
    """
    entries = [(name, e) for name, e in items if e is not None]
    if not entries:
        return None

    base_name, base = next(
        ((n, e) for n, e in entries if any(s.definition_en for s in e.senses)),
        next(((n, e) for n, e in entries if e.senses), entries[0]),
    )
    merged = base.model_copy(deep=True)

    translation = next((e.translation_vi for _, e in entries if e.translation_vi), None)
    translation_src = next(
        (
            ref
            for _, e in entries
            if e.translation_vi
            for s in e.senses
            for ref in s.sources
            if ref.field == "meaning_vi"
        ),
        None,
    )
    merged.translation_vi = translation

    pool: list[PronunciationEntry] = []
    pool_src: SourceRef | None = None
    for name, e in entries:
        if name == base_name:
            continue
        for s in e.senses:
            pool.extend(s.pronunciations)
            if s.pronunciations and pool_src is None:
                pool_src = next((r for r in s.sources if r.field == "pronunciation"), None)
    pool = _dedupe_pronunciations(pool)

    for sense in merged.senses:
        if not sense.pronunciations and pool:
            sense.pronunciations = [p.model_copy() for p in pool]
            if pool_src:
                sense.sources.append(pool_src.model_copy())

    if translation and len(merged.senses) == 1 and not merged.senses[0].meaning_vi:
        merged.senses[0].meaning_vi = translation
        if translation_src:
            merged.senses[0].sources.append(translation_src.model_copy())
    return merged