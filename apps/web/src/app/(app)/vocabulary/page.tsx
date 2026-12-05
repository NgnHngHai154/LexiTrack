"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { apiFetch } from "@/lib/api-client";

type Vocabulary = {
  id: string;
  word: string;
  is_favorite: boolean;
  status: string;
  meaning_vi: string | null;
  parts_of_speech: string[];
};
type Page<T> = { items: T[]; total: number; page: number; page_size: number };

export default function VocabularyPage() {
  const [items, setItems] = useState<Vocabulary[]>([]);
  const [query, setQuery] = useState("");
  const [word, setWord] = useState("");
  const [meaning, setMeaning] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const params = new URLSearchParams({ page: "1", page_size: "100" });
      if (query.trim()) params.set("q", query.trim());
      const page = await apiFetch<Page<Vocabulary>>(`/vocabularies?${params}`);
      setItems(page.items);
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không tải được từ vựng.");
    }
  }, [query]);

  useEffect(() => { void load(); }, [load]);

  async function addWord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    try {
      await apiFetch("/vocabularies", {
        method: "POST",
        body: JSON.stringify({
          word,
          senses: meaning.trim() ? [{ meaning_vi: meaning.trim() }] : [],
        }),
      });
      setWord("");
      setMeaning("");
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không lưu được từ.");
    }
  }

  async function removeWord(id: string) {
    if (!window.confirm("Xóa từ này khỏi kho từ vựng?")) return;
    try {
      await apiFetch(`/vocabularies/${id}`, { method: "DELETE" });
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không xóa được từ.");
    }
  }

  return (
    <main className="container page stack">
      <header className="page-header">
        <h1>Kho từ vựng</h1>
        <p className="muted">Tìm, lưu và quản lý từ của riêng bạn.</p>
      </header>
      <form className="card form" onSubmit={addWord}>
        <h2>Thêm nhanh một từ</h2>
        <div className="grid">
          <label>Từ hoặc cụm từ<input maxLength={255} onChange={(e) => setWord(e.target.value)} required value={word} /></label>
          <label>Nghĩa tiếng Việt (không bắt buộc)<input onChange={(e) => setMeaning(e.target.value)} value={meaning} /></label>
        </div>
        <button type="submit">Lưu từ</button>
      </form>
      <div className="row">
        <label style={{ flex: "1 1 260px" }}>Tìm kiếm<input onChange={(e) => setQuery(e.target.value)} placeholder="Từ hoặc nghĩa…" value={query} /></label>
        <span className="muted small">{items.length} kết quả</span>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <section className="card table-wrap">
        <table>
          <thead><tr><th>Từ</th><th>Nghĩa</th><th>Trạng thái</th><th /></tr></thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id}>
                <td><strong>{item.word}</strong>{item.is_favorite && <span aria-label="Yêu thích"> ★</span>}</td>
                <td>{item.meaning_vi ?? "—"}</td>
                <td><span className="pill">{item.status}</span></td>
                <td><button className="danger" onClick={() => void removeWord(item.id)} type="button">Xóa</button></td>
              </tr>
            ))}
            {!items.length && <tr><td className="muted" colSpan={4}>Chưa có từ phù hợp.</td></tr>}
          </tbody>
        </table>
      </section>
    </main>
  );
}