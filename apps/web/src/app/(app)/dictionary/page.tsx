"use client";

import { FormEvent, useState } from "react";

import { apiFetch } from "@/lib/api-client";

type Source = {
  provider: string;
  field: string;
  source_type: "dictionary" | "translation" | "ai" | "user";
  source_url: string | null;
  is_ai_generated: boolean;
  verification_status: "unverified" | "verified" | "user_edited";
};
type Sense = {
  part_of_speech: string | null;
  meaning_vi: string | null;
  definition_en: string | null;
  cefr_level: string | null;
  pronunciations: { accent: "UK" | "US" | null; ipa: string | null; audio_url: string | null }[];
  collocations: string[];
  examples: { sentence: string; translation: string | null }[];
  synonyms: string[];
  antonyms: string[];
  sources: Source[];
};
type Entry = { word: string; translation_vi: string | null; senses: Sense[] };
type Result = {
  provider: string;
  source_type: string;
  status: string;
  cached: boolean;
  entry: Entry | null;
};
type SearchResponse = {
  query: string;
  results: Result[];
  unavailable_sources: { provider: string; message: string; reason: string }[];
  merged: Entry | null;
};
type Collection = { id: string; name: string };

export default function DictionaryPage() {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [collectionIds, setCollectionIds] = useState<string[]>([]);
  const [editedMeaning, setEditedMeaning] = useState("");
  const [sourceNote, setSourceNote] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const [response, ownedCollections] = await Promise.all([
        apiFetch<SearchResponse>(`/dictionary/search?q=${encodeURIComponent(query.trim())}`),
        apiFetch<Collection[]>("/collections"),
      ]);
      setResult(response);
      setCollections(ownedCollections);
      setEditedMeaning(response.merged?.translation_vi ?? response.merged?.senses[0]?.meaning_vi ?? "");
      setCollectionIds([]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Tra cứu không thành công.");
    } finally {
      setBusy(false);
    }
  }

  async function saveWord() {
    if (!result?.merged) return;
    setError("");
    setNotice("");
    const senses = result.merged.senses.map((sense, index) => ({
      part_of_speech: sense.part_of_speech,
      meaning_vi: index === 0 && editedMeaning.trim() ? editedMeaning.trim() : sense.meaning_vi,
      definition_en: sense.definition_en,
      cefr_level: sense.cefr_level,
      pronunciations: sense.pronunciations,
      collocations: sense.collocations.map((phrase) => ({ phrase })),
      relations: [
        ...sense.synonyms.map((related_word) => ({ related_word, relation_type: "synonym" })),
        ...sense.antonyms.map((related_word) => ({ related_word, relation_type: "antonym" })),
      ],
      example_en: sense.examples[0]?.sentence,
      example_vi: sense.examples[0]?.translation,
      sources: sense.sources.map((source) => ({
        provider: source.provider,
        source_type: source.source_type,
        field_name: source.field,
        source_url: source.source_url,
        is_ai_generated: source.is_ai_generated,
        verification_status: source.verification_status,
      })),
    }));

    try {
      await apiFetch<{ id: string }>("/vocabularies", {
        method: "POST",
        body: JSON.stringify({
          word: result.merged.word || query.trim(),
          source: sourceNote.trim() || null,
          senses: senses.length
            ? senses
            : editedMeaning.trim()
              ? [{ meaning_vi: editedMeaning.trim() }]
              : [],
          collection_ids: collectionIds,
        }),
      });
      setNotice(`Đã lưu “${result.merged.word}”${collectionIds.length ? " vào bộ sưu tập đã chọn" : ""}.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không lưu được từ.");
    }
  }

  function toggleCollection(id: string) {
    setCollectionIds((current) =>
      current.includes(id) ? current.filter((value) => value !== id) : [...current, id],
    );
  }

  return (
    <main className="container page stack">
      <header className="page-header">
        <h1>Tra từ điển</h1>
        <p className="muted">Tra cứu nguồn được cấu hình, xem nguồn dữ liệu và chỉnh nghĩa trước khi lưu.</p>
      </header>
      <form className="card row" onSubmit={search}>
        <label style={{ flex: "1 1 300px" }}>Từ hoặc cụm từ<input maxLength={100} onChange={(e) => setQuery(e.target.value)} required value={query} /></label>
        <button disabled={busy} type="submit">{busy ? "Đang tra…" : "Tra cứu"}</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="success" role="status">{notice}</p>}
      {result && (
        <div className="stack">
          {!!result.unavailable_sources.length && (
            <section className="card stack">
              <h2>Nguồn chưa khả dụng</h2>
              {result.unavailable_sources.map((source) => (
                <p className="muted" key={source.provider}>{source.provider}: {source.message}</p>
              ))}
            </section>
          )}
          {result.results.map((item) => (
            <section className="card stack" key={item.provider}>
              <div className="spread">
                <h2>{item.provider}</h2><span className="pill">{item.status}{item.cached ? " · cache" : ""}</span>
              </div>
              {item.entry?.senses.map((sense, index) => (
                <div key={`${item.provider}-${index}`}>
                  <p><strong>{sense.part_of_speech || "Nghĩa"}</strong> · {sense.meaning_vi || sense.definition_en || "Không có chi tiết."}</p>
                  {sense.definition_en && <p className="muted">{sense.definition_en}</p>}
                  {!!sense.pronunciations.length && <p>{sense.pronunciations.map((p) => `${p.accent ?? "IPA"} ${p.ipa ?? ""}`).join(" · ")}</p>}
                  {sense.examples.map((example) => <p className="small" key={example.sentence}>“{example.sentence}”{example.translation ? ` — ${example.translation}` : ""}</p>)}
                  {!!sense.sources.length && <p className="muted small">Nguồn trường dữ liệu: {sense.sources.map((s) => `${s.provider} (${s.field})${s.is_ai_generated ? " · AI" : ""}`).join(", ")}</p>}
                </div>
              ))}
              {!item.entry && <p className="muted">Không tìm thấy mục từ từ nguồn này.</p>}
            </section>
          ))}
          {result.merged && (
            <section className="card stack">
              <h2>Kết quả tổng hợp: {result.merged.word}</h2>
              <label>Nghĩa tiếng Việt (có thể chỉnh trước khi lưu)<textarea onChange={(e) => setEditedMeaning(e.target.value)} value={editedMeaning} /></label>
              <label>Ghi chú nguồn tham khảo<input onChange={(e) => setSourceNote(e.target.value)} placeholder="URL hoặc ghi chú (không bắt buộc)" value={sourceNote} /></label>
              {collections.length > 0 && (
                <fieldset className="stack" style={{ border: 0, padding: 0 }}>
                  <legend>Bộ sưu tập</legend>
                  <div className="row">
                    {collections.map((collection) => (
                      <label className="row" key={collection.id}>
                        <input checked={collectionIds.includes(collection.id)} onChange={() => toggleCollection(collection.id)} type="checkbox" style={{ width: "auto", minHeight: 0 }} />
                        {collection.name}
                      </label>
                    ))}
                  </div>
                </fieldset>
              )}
              <div><button onClick={() => void saveWord()} type="button">Lưu từ vào kho</button></div>
            </section>
          )}
          {!result.results.length && <p className="muted">Không có nguồn nào trả kết quả. Hãy kiểm tra nguồn đã cấu hình.</p>}
        </div>
      )}
    </main>
  );
}