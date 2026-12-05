"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api-client";

type Dashboard = {
  total_saved: number;
  total_learned: number;
  learning_count: number;
  mastered_count: number;
  review_due_count: number;
  new_words_today_remaining: number;
  current_streak: number;
  longest_streak: number;
};

const metrics: [keyof Dashboard, string][] = [
  ["total_saved", "Từ đã lưu"],
  ["total_learned", "Đã bắt đầu học"],
  ["learning_count", "Đang học"],
  ["mastered_count", "Đã ghi nhớ"],
  ["review_due_count", "Đến hạn ôn"],
  ["new_words_today_remaining", "Còn lại hôm nay"],
  ["current_streak", "Streak hiện tại"],
  ["longest_streak", "Streak dài nhất"],
];

export default function DashboardPage() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<Dashboard>("/statistics/dashboard")
      .then(setData)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Không tải được dữ liệu."));
  }, []);

  return (
    <main className="container page stack">
      <header className="page-header">
        <h1>Tổng quan học tập</h1>
        <p className="muted">Theo dõi tiến độ và tiếp tục phiên học của bạn.</p>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {!data && !error && <p className="muted">Đang tải thống kê…</p>}
      {data && (
        <section className="grid">
          {metrics.map(([key, label]) => (
            <article className="card" key={key}>
              <p className="muted small">{label}</p>
              <p className="metric">{data[key]}</p>
            </article>
          ))}
        </section>
      )}
      <section className="grid">
        <Link className="card" href="/dictionary"><h2>Tra và lưu từ</h2><p className="muted">Tra cứu nguồn từ điển rồi lưu vào bộ sưu tập.</p></Link>
        <Link className="card" href="/learn"><h2>Học từ mới</h2><p className="muted">Tiếp tục mục tiêu từ mới hôm nay.</p></Link>
        <Link className="card" href="/review"><h2>Ôn tập</h2><p className="muted">Kiểm tra các từ đến hạn theo lịch SRS.</p></Link>
      </section>
    </main>
  );
}