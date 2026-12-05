"use client";

import { useCallback, useEffect, useState } from "react";

import { apiFetch } from "@/lib/api-client";
import { formatDuration } from "@/lib/utils";

type Cell = {
  date: string;
  in_month: boolean;
  level: number;
  new_words: number;
  reviews: number;
  goal_target: number;
  goal_completed: boolean;
};
type Calendar = {
  year: number;
  month: number;
  weekday_labels: string[];
  weeks: Cell[][];
  streak: { current_streak: number; longest_streak: number; at_risk: boolean };
  today_goal: { target: number; completed: number; remaining: number; percent: number };
};
type DayDetail = {
  date: string;
  new_words_completed: number;
  reviews_completed: number;
  accuracy: number | null;
  study_seconds: number;
  words_learned: { vocabulary_id: string; word: string }[];
};

export default function TrackerPage() {
  const [month, setMonth] = useState(() => new Date());
  const [data, setData] = useState<Calendar | null>(null);
  const [detail, setDetail] = useState<DayDetail | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const params = new URLSearchParams({ year: String(month.getFullYear()), month: String(month.getMonth() + 1) });
      setData(await apiFetch<Calendar>(`/tracker/calendar?${params}`));
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không tải được lịch học.");
    }
  }, [month]);

  useEffect(() => { void load(); }, [load]);

  async function showDay(date: string) {
    try {
      setDetail(await apiFetch<DayDetail>(`/tracker/days/${date}`));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không tải được hoạt động ngày.");
    }
  }

  function moveMonth(amount: number) {
    setMonth((current) => new Date(current.getFullYear(), current.getMonth() + amount, 1));
    setDetail(null);
  }

  return (
    <main className="container page stack">
      <header className="page-header">
        <h1>Learning tracker</h1>
        <p className="muted">Lịch hoạt động theo múi giờ cá nhân và mục tiêu ngày.</p>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {data && (
        <>
          <section className="grid">
            <article className="card"><p className="muted">Streak hiện tại</p><p className="metric">{data.streak.current_streak} ngày</p>{data.streak.at_risk && <p className="small">Hãy hoàn thành mục tiêu hôm nay để giữ streak.</p>}</article>
            <article className="card"><p className="muted">Streak dài nhất</p><p className="metric">{data.streak.longest_streak} ngày</p></article>
            <article className="card"><p className="muted">Mục tiêu hôm nay</p><p className="metric">{data.today_goal.completed}/{data.today_goal.target}</p><progress max={data.today_goal.target} value={data.today_goal.completed} style={{ width: "100%" }} /></article>
          </section>
          <section className="card stack">
            <div className="spread">
              <button className="secondary" onClick={() => moveMonth(-1)} type="button">← Tháng trước</button>
              <h2>{new Intl.DateTimeFormat("vi", { month: "long", year: "numeric" }).format(month)}</h2>
              <button className="secondary" onClick={() => moveMonth(1)} type="button">Tháng sau →</button>
            </div>
            <div className="calendar" role="grid" aria-label="Lịch hoạt động">
              {data.weekday_labels.map((label) => <strong className="small muted" key={label} style={{ textAlign: "center" }}>{label}</strong>)}
              {data.weeks.flat().map((cell) => (
                <button
                  aria-label={`${cell.date}: ${cell.new_words} từ mới, ${cell.reviews} lượt ôn`}
                  className={`calendar-cell level-${cell.level}${cell.in_month ? "" : " out-month"}`}
                  key={cell.date}
                  onClick={() => void showDay(cell.date)}
                  type="button"
                >
                  <span>{Number(cell.date.slice(-2))}</span>
                  {cell.new_words + cell.reviews > 0 && <small style={{ display: "block" }}>{cell.new_words + cell.reviews}</small>}
                </button>
              ))}
            </div>
            <p className="muted small">Màu xám: chưa học · nhạt: có hoạt động · xanh: hoàn thành mục tiêu · đậm: vượt mục tiêu.</p>
          </section>
        </>
      )}
      {detail && (
        <section className="card stack">
          <h2>Hoạt động ngày {detail.date}</h2>
          <p>{detail.new_words_completed} từ mới · {detail.reviews_completed} từ ôn · {detail.accuracy === null ? "Chưa có đáp án" : `${Math.round(detail.accuracy * 100)}% chính xác`} · {formatDuration(detail.study_seconds)}</p>
          <h3>Từ mới đã học</h3>
          <ul>{detail.words_learned.map((word) => <li key={word.vocabulary_id}>{word.word}</li>)}</ul>
        </section>
      )}
    </main>
  );
}