"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { register } from "@/lib/auth";

export default function RegisterPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    const form = new FormData(event.currentTarget);
    try {
      await register({
        full_name: String(form.get("full_name")),
        email: String(form.get("email")),
        password: String(form.get("password")),
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
      });
      router.replace("/dashboard");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể tạo tài khoản.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div>
        <h1>Tạo tài khoản</h1>
        <p className="muted">Mục tiêu mặc định là 5 từ mới mỗi ngày.</p>
      </div>
      <form className="form" onSubmit={submit}>
        <label>Họ tên<input autoComplete="name" maxLength={255} name="full_name" required /></label>
        <label>Email<input autoComplete="email" name="email" required type="email" /></label>
        <label>Mật khẩu<input autoComplete="new-password" minLength={8} name="password" required type="password" /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <button disabled={busy} type="submit">{busy ? "Đang tạo tài khoản…" : "Đăng ký"}</button>
      </form>
      <p className="muted small">Đã có tài khoản? <Link href="/login">Đăng nhập</Link></p>
    </>
  );
}