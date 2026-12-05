import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LexiTrack",
  description: "Học từ vựng tiếng Anh và ghi nhớ lâu dài.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}