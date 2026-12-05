"use client";

import { FormEvent, useState } from "react";

import { apiFetch } from "@/lib/api-client";

type Question = {
  quiz_type: string;
  sense_id: string | null;
  input_kind: "choice" | "text" | "rating";
  prompt: string;
  stimulus: string | null;
  options: string[];
};
type ReviewItem = {
  card: { vocabulary_id: string; word: string; meaning_vi: string | null; definition_en: string | null };
  question: Question;
  overdue_days: number;
};
type ReviewSession = { session_id: string; queue: { total_due: number; items: ReviewItem[] } };
type ReviewResult = { is_correct: boolean; correct_answer: string | null; interval_days: number };

export default function ReviewPage() {
  const [session, setSession] = useState<ReviewSession | null>(null);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState("");
  const [rating, setRating] = useState(3);
  const [result, setResult] = useState<ReviewResult | null>(null);
  const [dashboard, setDashboard] = useState<{ due_today: number; overdue: number; reviewed_today: number } | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadDashboard() {
    try {
      setDashboard(await apiFetch("/review/dashboard"));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không tải được lịch ôn.");
    }
  }

  async function start() {
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const current = await apiFetch<ReviewSession>("/review/sessions?limit=20", { method: "POST" });
      setSession(current);
      setIndex(0);
      setResult(null);
      setAnswer("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không bắt đầu được phiên ôn.");
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session) return;
    const current = session.queue.items[index];
    setBusy(true);
    setError("");
    try {
      const body: Record<string, unknown> = {
        session_id: session.session_id,
        client_request_id: crypto.randomUUID(),
        vocabulary_id: current.card.vocabulary_id,
        sense_id: current.question.sense_id,
        quiz_type: current.question.quiz_type,
        rating,
      };
      if (current.question.input_kind === "rating") body.rating = rating;
      else body.answer = answer;
      const response = await apiFetch<ReviewResult>("/review/submit", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setResult(response);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không ghi nhận được kết quả ôn.");
    } finally {
      setBusy(false);
    }
  }

  async function next() {
    if (!session) return;
    if (index + 1 < session.queue.items.length) {
      setIndex(index + 1);
      setAnswer("");
      setRating(3);
      setResult(null);
      return;
    }
    setBusy(true);
    try {
      const summary = await apiFetch<{ total_answers: number; accuracy: number | null }>(
        `/review/sessions/${session.session_id}/complete`,
        { method: "POST" },
      );
      setMessage(`Hoàn thành ${summary.total_answers} lượt ôn${summary.accuracy === null ? "" : ` · chính xác ${Math.round(summary.accuracy * 100)}%`}.`);
      setSession(null);
      await loadDashboard();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể hoàn tất phiên ôn.");
    } finally {
      setBusy(false);
    }
  }

  const current = session?.queue.items[index];
  return (
    <main className="container page stack">
      <header className="page-header">
        <h1>Ôn tập</h1>
        <p className="muted">Ôn các từ đã đến hạn. Đánh giá Again / Hard / Good / Easy sau mỗi câu.</p>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {message && <p className="success" role="status">{message}</p>}
      {!session && (
        <section className="card stack">
          <button disabled={busy} onClick={() => void start()} type="button">Bắt đầu ôn tập</button>
          <button className="secondary" onClick={() => void loadDashboard()} type="button">Tải lịch ôn hôm nay</button>
          {dashboard && <p>Đến hạn: {dashboard.due_today} · Quá hạn: {dashboard.overdue} · Đã ôn: {dashboard.reviewed_today}</p>}
        </section>
      )}
      {current && session && (
        <section className="card stack">
          <div className="spread"><span className="pill">{index + 1}/{session.queue.items.length}</span><span className="muted">Quá hạn {current.overdue_days} ngày</span></div>
          <h2>{current.card.word}</h2>
          {(current.card.meaning_vi || current.card.definition_en) && <p className="muted">{current.card.meaning_vi || current.card.definition_en}</p>}
          <form className="form" onSubmit={submit}>
            <p>{current.question.prompt}</p>
            {current.question.stimulus && <p className="card">{current.question.stimulus}</p>}
            {current.question.input_kind === "choice" ? (
              <div className="options">
                {current.question.options.map((option) => (
                  <button disabled={!!result} key={option} onClick={() => setAnswer(option)} type="button">{answer === option ? "✓ " : ""}{option}</button>
                ))}
              </div>
            ) : current.question.input_kind === "rating" ? (
              <label>Đánh giá
                <select onChange={(e) => setRating(Number(e.target.value))} value={rating}>
                  <option value={1}>Again — Không nhớ</option><option value={2}>Hard — Khó</option>
                  <option value={3}>Good — Nhớ được</option><option value={4}>Easy — Dễ</option>
                </select>
              </label>
            ) : (
              <label>Đáp án<input autoComplete="off" disabled={!!result} onChange={(e) => setAnswer(e.target.value)} value={answer} /></label>
            )}
            {!result ? (
              <fieldset className="row" style={{ border: 0, padding: 0 }}>
                <legend className="small muted">Mức độ nhớ</legend>
                {[["Again", 1], ["Hard", 2], ["Good", 3], ["Easy", 4]].map(([label, value]) => (
                  <button className={rating === value ? "" : "secondary"} key={value} onClick={() => setRating(Number(value))} type="button">{label}</button>
                ))}
              </fieldset>
            ) : null}
            {!result ? <button disabled={busy || (current.question.input_kind !== "rating" && !answer.trim())} type="submit">Gửi kết quả</button> : (
              <div className="stack">
                <p className={result.is_correct ? "success" : "error"}>{result.is_correct ? "Chính xác!" : `Đáp án: ${result.correct_answer ?? current.card.word}`}</p>
                <p className="muted">Lịch ôn tiếp theo: {result.interval_days} ngày.</p>
                <button disabled={busy} onClick={() => void next()} type="button">{index + 1 < session.queue.items.length ? "Từ tiếp theo" : "Hoàn tất ôn tập"}</button>
              </div>
            )}
          </form>
        </section>
      )}
    </main>
  );
}