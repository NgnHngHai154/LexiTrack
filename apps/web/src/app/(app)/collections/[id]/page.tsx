"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { apiFetch } from "@/lib/api-client";

type Word = { id: string; word: string; status: string; meaning_vi: string | null };
type WordPage = { items: Word[]; total: number };
type CollectionStats = {
  total: number;
  new: number;
  learning: number;
  review: number;
  mastered: number;
  archived: number;
  completion_rate: number;
};

export default function CollectionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [words, setWords] = useState<Word[]>([]);
  const [allWords, setAllWords] = useState<Word[]>([]);
  const [stats, setStats] = useState<CollectionStats | null>(null);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [inCollection, available, collectionStats] = await Promise.all([
        apiFetch<WordPage>(`/vocabularies?collection_id=${id}&page_size=100`),
        apiFetch<WordPage>("/vocabularies?page_size=100"),
        apiFetch<CollectionStats>(`/statistics/collections/${id}`),
      ]);
      setWords(inCollection.items);
      setAllWords(available.items);
      setStats(collectionStats);
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không tải được bộ sưu tập.");
    }
  }, [id]);

  useEffect(() => { void load(); }, [load]);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      await apiFetch(`/collections/${id}/words`, {
        method: "POST",
        body: JSON.stringify({ vocabulary_ids: [selected] }),
      });
      setSelected("");
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thêm được từ.");
    }
  }

  async function remove(wordId: string) {
    try {
      await apiFetch(`/collections/${id}/words/${wordId}`, { method: "DELETE" });
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không xóa được từ khỏi bộ sưu tập.");
    }
  }

  const availableWords = allWords.filter((word) => !words.some((item) => item.id === word.id));
  return (
    <main className="container page stack">
      <header className="page-header">
        <Link className="muted small" href="/collections">← Bộ sưu tập</Link>
        <h1>Chi tiết bộ sưu tập</h1>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {stats && (
        <section className="grid">
          {[
            ["Tổng", stats.total], ["Mới", stats.new], ["Đang học", stats.learning],
            ["Ôn tập", stats.review], ["Đã nhớ", stats.mastered],
          ].map(([label, count]) => <article className="card" key={label}><p className="muted">{label}</p><p className="metric">{count}</p></article>)}
        </section>
      )}
      <form className="card row" onSubmit={add}>
        <label style={{ flex: "1 1 260px" }}>Thêm từ hiện có
          <select onChange={(e) => setSelected(e.target.value)} required value={selected}>
            <option value="">Chọn từ…</option>
            {availableWords.map((word) => <option key={word.id} value={word.id}>{word.word}</option>)}
          </select>
        </label>
        <button disabled={!selected} type="submit">Thêm</button>
      </form>
      <section className="card table-wrap">
        <table>
          <thead><tr><th>Từ</th><th>Nghĩa</th><th>Trạng thái</th><th /></tr></thead>
          <tbody>
            {words.map((word) => (
              <tr key={word.id}>
                <td>{word.word}</td><td>{word.meaning_vi ?? "—"}</td><td>{word.status}</td>
                <td><button className="secondary" onClick={() => void remove(word.id)} type="button">Gỡ</button></td>
              </tr>
            ))}
            {!words.length && <tr><td className="muted" colSpan={4}>Bộ sưu tập chưa có từ.</td></tr>}
          </tbody>
        </table>
      </section>
    </main>
  );
}