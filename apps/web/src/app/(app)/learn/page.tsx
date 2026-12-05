"use client";

import { FormEvent, useState } from "react";

import { apiFetch } from "@/lib/api-client";

type Question = {
  quiz_type: string;
  vocabulary_id: string;
  sense_id: string | null;
  input_kind: "choice" | "text" | "rating";
  prompt: string;
  stimulus: string | null;
  options: string[];
};
type Item = {
  card: { vocabulary_id: string; word: string; meaning_vi: string | null; definition_en: string | null };
  questions: Question[];
};
type Session = { session_id: string; items: Item[]; goal: { completed: number; target: number; remaining: number } };
type Result = { is_correct: boolean; correct_answer: string | null; credited_new_word: boolean; goal: { completed: number; target: number } };

export default function LearningPage() {
  const [session, setSession] = useState<Session | null>(null);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [summary, setSummary] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function start() {
    setError("");
    setSummary("");
    setBusy(true);
    try {
      const today = await apiFetch<{ open_session_id: string | null }>("/learning/today");
      const current = today.open_session_id
        ? await apiFetch<Session>(`/learning/sessions/${today.open_session_id}`)
        : await apiFetch<Session>("/learning/sessions", { method: "POST", body: JSON.stringify({}) });
      setSession(current);
      setIndex(0);
      setAnswer("");
      setResult(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không bắt đầu được phiên học.");
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session) return;
    const item = session.items[index];
    const question = item.questions[0];
    setError("");
    setBusy(true);
    try {
      const answerBody: Record<string, unknown> = {
        client_request_id: crypto.randomUUID(),
        vocabulary_id: item.card.vocabulary_id,
        sense_id: question.sense_id,
        quiz_type: question.quiz_type,
      };
      if (question.input_kind === "rating") answerBody.rating = Number(answer);
      else answerBody.answer = answer;
      const response = await apiFetch<Result>(
        `/learning/sessions/${session.session_id}/records`,
        { method: "POST", body: JSON.stringify(answerBody) },
      );
      setResult(response);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không ghi nhận được câu trả lời.");
    } finally {
      setBusy(false);
    }
  }

  async function next() {
    if (!session) return;
    if (index + 1 < session.items.length) {
      setIndex(index + 1);
      setAnswer("");
      setResult(null);
      return;
    }
    setBusy(true);
    try {
      const final = await apiFetch<{ new_words_credited: number; goal: { completed: number; target: number } }>(
        `/learning/sessions/${session.session_id}/complete`,
        { method: "POST" },
      );
      setSummary(`Đã học xong ${final.new_words_credited} từ. Mục tiêu hôm nay: ${final.goal.completed}/${final.goal.target}.`);
      setSession(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể hoàn tất phiên.");
    } finally {
      setBusy(false);
    }
  }

  const item = session?.items[index];
  const question = item?.questions[0];
  return (
    <main className="container page stack">
      <header className="page-header">
        <h1>Học từ mới</h1>
        <p className="muted">Từ chỉ được tính vào mục tiêu sau khi hoàn thành câu kiểm tra hợp lệ.</p>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {summary && <p className="success" role="status">{summary}</p>}
      {!session && <section className="card stack"><p>Bắt đầu hoặc tiếp tục phiên học hôm nay.</p><button disabled={busy} onClick={() => void start()} type="button">Bắt đầu học</button></section>}
      {item && question && (
        <section className="card stack">
          <div className="spread"><span className="pill">Từ {index + 1}/{session?.items.length}</span><span className="muted">Mục tiêu {session?.goal.completed}/{session?.goal.target}</span></div>
          <h2>{item.card.word}</h2>
          {(item.card.meaning_vi || item.card.definition_en) && <p className="muted">{item.card.meaning_vi || item.card.definition_en}</p>}
          <form className="form" onSubmit={submit}>
            <p>{question.prompt}</p>
            {question.stimulus && <p className="card">{question.stimulus}</p>}
            {question.input_kind === "choice" ? (
              <div className="options">
                {question.options.map((option) => (
                  <button disabled={!!result} key={option} onClick={() => setAnswer(option)} type="button">
                    {answer === option ? "✓ " : ""}{option}
                  </button>
                ))}
              </div>
            ) : question.input_kind === "rating" ? (
              <div className="row">
                {["Again", "Hard", "Good", "Easy"].map((label, optionIndex) => (
                  <button className={Number(answer) === optionIndex + 1 ? "" : "secondary"} disabled={!!result} key={label} onClick={() => setAnswer(String(optionIndex + 1))} type="button">{label}</button>
                ))}
              </div>
            ) : (
              <label>Đáp án<input autoComplete="off" disabled={!!result} onChange={(e) => setAnswer(e.target.value)} value={answer} /></label>
            )}
            {!result ? <button disabled={busy || !answer.trim()} type="submit">Kiểm tra</button> : (
              <div className="stack">
                <p className={result.is_correct ? "success" : "error"}>{result.is_correct ? "Chính xác!" : `Chưa đúng. Đáp án: ${result.correct_answer ?? item.card.word}`}</p>
                <p className="muted">{result.credited_new_word ? "Từ đã được tính vào mục tiêu hôm nay." : "Câu trả lời đã được ghi nhận."}</p>
                <button disabled={busy} onClick={() => void next()} type="button">{index + 1 < (session?.items.length ?? 0) ? "Từ tiếp theo" : "Hoàn thành phiên"}</button>
              </div>
            )}
          </form>
        </section>
      )}
    </main>
  );
}