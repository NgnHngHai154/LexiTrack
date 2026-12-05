"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { apiFetch } from "@/lib/api-client";

type Collection = {
  id: string;
  name: string;
  description: string | null;
  word_count: number;
  mastered_count: number;
  progress: number;
};

export default function CollectionsPage() {
  const [collections, setCollections] = useState<Collection[]>([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setCollections(await apiFetch<Collection[]>("/collections"));
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không tải được bộ sưu tập.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    try {
      await apiFetch("/collections", {
        method: "POST",
        body: JSON.stringify({ name: String(form.get("name")), description: String(form.get("description") || "") }),
      });
      formElement.reset();
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không tạo được bộ sưu tập.");
    }
  }

  return (
    <main className="container page stack">
      <header className="page-header">
        <h1>Bộ sưu tập</h1>
        <p className="muted">Nhóm từ theo mục tiêu học, chủ đề hoặc nguồn tài liệu.</p>
      </header>
      <form className="card form" onSubmit={create}>
        <h2>Tạo bộ sưu tập</h2>
        <div className="grid">
          <label>Tên<input maxLength={100} name="name" required /></label>
          <label>Mô tả<input maxLength={2000} name="description" /></label>
        </div>
        <button type="submit">Tạo mới</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      <section className="grid">
        {collections.map((collection) => (
          <Link className="card" href={`/collections/${collection.id}`} key={collection.id}>
            <h2>{collection.name}</h2>
            <p className="muted">{collection.description || "Không có mô tả."}</p>
            <p>{collection.word_count} từ · {collection.mastered_count} đã ghi nhớ</p>
            <progress max={1} value={collection.progress} style={{ width: "100%" }} />
          </Link>
        ))}
        {!collections.length && <p className="muted">Bạn chưa tạo bộ sưu tập nào.</p>}
      </section>
    </main>
  );
}