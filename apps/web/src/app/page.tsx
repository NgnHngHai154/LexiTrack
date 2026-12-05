import Link from "next/link";

export default function HomePage() {
  return (
    <main className="container home-hero">
      <span className="pill">LexiTrack · học từ vựng có hệ thống</span>
      <h1>Học từ mới hôm nay. Ghi nhớ lâu hơn ngày mai.</h1>
      <p>
        Tra cứu, lưu từ theo bộ sưu tập, học mỗi ngày và ôn tập đúng thời điểm với lịch học thích
        ứng. Theo dõi tiến độ của bạn qua thống kê và streak.
      </p>
      <div className="row">
        <Link className="button" href="/register">Tạo tài khoản</Link>
        <Link className="button secondary" href="/login">Đăng nhập</Link>
      </div>
      <section className="grid" style={{ marginTop: "3rem" }}>
        {[
          ["Tra cứu", "Tổng hợp kết quả từ các nguồn từ điển khả dụng."],
          ["Học & ôn tập", "Quiz và lịch ôn theo từng từ để củng cố trí nhớ."],
          ["Theo dõi", "Mục tiêu ngày, streak, lịch hoạt động và thống kê."],
        ].map(([title, detail]) => (
          <article className="card" key={title}>
            <h2>{title}</h2>
            <p className="muted">{detail}</p>
          </article>
        ))}
      </section>
    </main>
  );
}