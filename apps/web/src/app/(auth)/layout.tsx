import Link from "next/link";

export default function AuthLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <main className="auth-page">
      <section className="card auth-card stack">
        <Link className="brand" href="/">LexiTrack</Link>
        {children}
      </section>
    </main>
  );
}
