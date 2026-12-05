"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api-client";
import { formatDuration } from "@/lib/utils";

type DailyRow = {
  date: string;
  new_words: number;
  reviews: number;
  total_answers: number;
  correct_answers: number;
  accuracy: number | null;
  study_seconds: number;
  goal_target: number;
  completion_rate: number;
};
type DailyStats = {
  start: string;
  end: string;
  rows: DailyRow[];
  total_new_words: number;
  total_reviews: number;
  total_study_seconds: number;
  overall_accuracy: number | null;
  days_goal_completed: number;
};
type Retention = {
  total_assessed: number;
  distribution: Record<string, number>;
  average_score: number | null;
  weakest: { vocabulary_id: string; word: string; tier: string; score: number }[];
};

export default function StatisticsPage() {
  const [daily, setDaily] = useState<DailyStats | null>(null);
  const [retention, setRetention] = useState<Retention | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      apiFetch<DailyStats>("/statistics/daily"),
      apiFetch<Retention>("/statistics/retention"),
    ]).then(([dailyStats, retentionStats]) => {
      setDaily(dailyStats);
      setRetention(retentionStats);
    }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Không tải được thống kê."));
  }, []);

  return (
    <main className="container page stack">
      <header className="page-header">
        <h1>Thống kê</h1>
        <p className="muted">Tổng hợp từ lịch sử học và ôn tập trong 30 ngày gần đây.</p>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {!daily && !error && <p className="muted">Đang tải thống kê…</p>}
      {daily && (
        <>
          <section className="grid">
            <article className="card"><p className="muted">Từ mới</p><p className="metric">{daily.total_new_words}</p></article>
            <article className="card"><p className="muted">Từ đã ôn</p><p className="metric">{daily.total_reviews}</p></article>
            <article className="card"><p className="muted">Thời gian học</p><p className="metric">{formatDuration(daily.total_study_seconds)}</p></article>
            <article className="card"><p className="muted">Độ chính xác</p><p className="metric">{daily.overall_accuracy === null ? "—" : `${Math.round(daily.overall_accuracy * 100)}%`}</p></article>
            <article className="card"><p className="muted">Ngày đạt mục tiêu</p><p className="metric">{daily.days_goal_completed}</p></article>
          </section>
          <section className="card stack">
            <h2>Hoạt động theo ngày</h2>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Ngày</th><th>Từ mới</th><th>Ôn tập</th><th>Đúng</th><th>Thời gian</th><th>Mục tiêu</th></tr></thead>
                <tbody>
                  {daily.rows.slice().reverse().map((row) => (
                    <tr key={row.date}>
                      <td>{row.date}</td><td>{row.new_words}</td><td>{row.reviews}</td>
                      <td>{row.accuracy === null ? "—" : `${Math.round(row.accuracy * 100)}%`}</td>
                      <td>{formatDuration(row.study_seconds)}</td>
                      <td>{row.new_words}/{row.goal_target}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
      {retention && (
        <section className="card stack">
          <h2>Khả năng ghi nhớ</h2>
          <p className="muted">{retention.total_assessed} từ được đánh giá · điểm trung bình {retention.average_score === null ? "—" : `${Math.round(retention.average_score * 100)}%`}</p>
          <div className="row">{Object.entries(retention.distribution).map(([tier, count]) => <span className="pill" key={tier}>{tier}: {count}</span>)}</div>
          <h3>Từ cần ưu tiên</h3>
          <ul>{retention.weakest.map((word) => <li key={word.vocabulary_id}>{word.word} — {word.tier} ({Math.round(word.score * 100)}%)</li>)}</ul>
        </section>
      )}
    </main>
  );
}