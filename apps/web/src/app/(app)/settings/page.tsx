"use client";

import { FormEvent, useEffect, useState } from "react";

import { apiFetch } from "@/lib/api-client";

type User = { full_name: string; email: string; timezone: string; daily_goal: number };

export default function SettingsPage() {
  const [user, setUser] = useState<User | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<User>("/users/me")
      .then(setUser)
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Không tải được hồ sơ."));
  }, []);

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setError("");
    setNotice("");
    try {
      const updated = await apiFetch<User>("/users/me", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: String(form.get("full_name")),
          timezone: String(form.get("timezone")),
          daily_goal: Number(form.get("daily_goal")),
        }),
      });
      setUser(updated);
      setNotice("Đã cập nhật hồ sơ và mục tiêu.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không cập nhật được hồ sơ.");
    }
  }

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    setError("");
    setNotice("");
    try {
      await apiFetch("/users/me/password", {
        method: "POST",
        body: JSON.stringify({
          current_password: String(form.get("current_password")),
          new_password: String(form.get("new_password")),
        }),
      });
      formElement.reset();
      setNotice("Đã đổi mật khẩu. Các phiên đăng nhập khác đã bị thu hồi.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không đổi được mật khẩu.");
    }
  }

  return (
    <main className="container page stack">
      <header className="page-header">
        <h1>Cài đặt</h1>
        <p className="muted">Quản lý thông tin tài khoản, múi giờ và mục tiêu học mỗi ngày.</p>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {notice && <p className="success" role="status">{notice}</p>}
      {user && (
        <form className="card form" onSubmit={saveProfile}>
          <h2>Hồ sơ</h2>
          <p className="muted small">{user.email}</p>
          <label>Họ tên<input defaultValue={user.full_name} maxLength={255} name="full_name" required /></label>
          <label>Múi giờ IANA<input defaultValue={user.timezone} name="timezone" required /></label>
          <label>Mục tiêu từ mới mỗi ngày<input defaultValue={user.daily_goal} max={100} min={1} name="daily_goal" required type="number" /></label>
          <button type="submit">Lưu thay đổi</button>
        </form>
      )}
      <form className="card form" onSubmit={changePassword}>
        <h2>Đổi mật khẩu</h2>
        <label>Mật khẩu hiện tại<input autoComplete="current-password" minLength={8} name="current_password" required type="password" /></label>
        <label>Mật khẩu mới<input autoComplete="new-password" minLength={8} name="new_password" required type="password" /></label>
        <button type="submit">Đổi mật khẩu</button>
      </form>
    </main>
  );
}