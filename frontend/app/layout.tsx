import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "법원 경매물건 분석",
  description: "공식 데이터 우선 · 권리관계는 자동 확정하지 않음",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body>
        <header className="bg-slate-900 text-white px-6 py-3 flex items-center justify-between">
          <a href="/" className="font-bold">법원 경매물건 수집·분석</a>
          <span className="text-xs bg-amber-500 text-slate-900 rounded px-2 py-1">
            ⚠ 데모(SAMPLE) 데이터 · 공식 정보 아님
          </span>
        </header>
        <main className="max-w-6xl mx-auto p-6">{children}</main>
      </body>
    </html>
  );
}
