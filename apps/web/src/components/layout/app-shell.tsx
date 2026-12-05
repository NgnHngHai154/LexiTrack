"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { getAccessToken, signOut } from "@/lib/api-client";

const links = [
  ["/dashboard", "Tổng quan"],
  ["/dictionary", "Tra từ"],
  ["/vocabulary", "Từ vựng"],
  ["/collections", "Bộ sưu tập"],
  ["/learn", "Học từ mới"],
  ["/review", "Ôn tập"],
  ["/tracker", "Lịch học"],
  ["/statistics", "Thống kê"],
  ["/settings", "Cài đặt"],
];

export function AppShell({ children }: Readonly<{ children: React.ReactNode }>) {
  const pathname = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [logoutError, setLogoutError] = useState("");

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/login");
      return;
    }
    setReady(true);
  }, [router]);

  async function handleSignOut() {
    try {
      await signOut();
      router.replace("/login");
    } catch (reason) {
      setLogoutError(reason instanceof Error ? reason.message : "Không thể thu hồi phiên đăng nhập trên máy chủ.");
    }
  }

  if (!ready) return <main className="container page muted">Đang kiểm tra phiên đăng nhập…</main>;
  return (
    <>
      <header className="nav">
        <div className="container nav-inner">
          <Link className="brand" href="/dashboard">LexiTrack</Link>
          <nav className="nav-links" aria-label="Điều hướng chính">
            {links.map(([href, label]) => (
              <Link
                aria-current={pathname === href || pathname.startsWith(`${href}/`) ? "page" : undefined}
                className={pathname === href || pathname.startsWith(`${href}/`) ? "active" : ""}
                href={href}
                key={href}
              >
                {label}
              </Link>
            ))}
            <button className="secondary" onClick={handleSignOut} type="button">Đăng xuất</button>
          </nav>
        </div>
      </header>
      {logoutError && <p className="container error" role="alert">{logoutError} Bạn đã được đăng xuất khỏi trình duyệt này; hãy đăng nhập lại.</p>}
      {children}
    </>
  );
}
