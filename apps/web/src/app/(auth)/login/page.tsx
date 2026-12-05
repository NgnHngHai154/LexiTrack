"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { login } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    const form = new FormData(event.currentTarget);
    try {
      await login(String(form.get("email")), String(form.get("password")));
      router.replace("/dashboard");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể đăng nhập.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div>
        <h1>Đăng nhập</h1>
        <p className="muted">Tiếp tục hành trình học từ vựng của bạn.</p>
      </div>
      <form className="form" onSubmit={submit}>
        <label>Email<input autoComplete="email" name="email" required type="email" /></label>
        <label>Mật khẩu<input autoComplete="current-password" minLength={8} name="password" required type="password" /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <button disabled={busy} type="submit">{busy ? "Đang đăng nhập…" : "Đăng nhập"}</button>
      </form>
      <p className="muted small">Chưa có tài khoản? <Link href="/register">Đăng ký</Link></p>
    </>
  );
}