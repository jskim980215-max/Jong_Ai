"use client";

import { useEffect, useState } from "react";
import { getDailyReport, login, refreshDailyReport, won } from "../lib/api";

const TOKEN_KEY = "auction_token";

export default function DailyReportPage() {
  const [token, setToken] = useState<string | null>(null);
  const [report, setReport] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [email, setEmail] = useState("admin@example.com");
  const [pw, setPw] = useState("admin1234");

  useEffect(() => {
    try {
      const t = localStorage.getItem(TOKEN_KEY);
      if (t) setToken(t);
    } catch {}
  }, []);

  useEffect(() => {
    if (!token) return;
    setLoading(true);
    getDailyReport(token)
      .then(setReport)
      .catch(() => setErr("리포트를 불러오지 못했습니다. 다시 로그인해 주세요."))
      .finally(() => setLoading(false));
  }, [token]);

  async function doLogin(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      const t = await login(email, pw);
      try { localStorage.setItem(TOKEN_KEY, t); } catch {}
      setToken(t);
    } catch {
      setErr("로그인 실패 — 이메일/비밀번호를 확인하세요.");
    }
  }

  async function doRefresh() {
    if (!token) return;
    setLoading(true);
    try { setReport(await refreshDailyReport(token)); } catch { setErr("새로고침 실패"); }
    finally { setLoading(false); }
  }

  function logout() {
    try { localStorage.removeItem(TOKEN_KEY); } catch {}
    setToken(null); setReport(null);
  }

  if (!token) {
    return (
      <div className="max-w-sm mx-auto bg-white border rounded-lg p-6 mt-6">
        <h1 className="font-bold mb-1">일일 리포트 로그인</h1>
        <p className="text-xs text-slate-500 mb-4">데모 계정: admin@example.com / admin1234</p>
        <form onSubmit={doLogin} className="space-y-2">
          <input className="w-full border rounded px-3 py-2 text-sm" value={email}
            onChange={(e) => setEmail(e.target.value)} placeholder="이메일" />
          <input className="w-full border rounded px-3 py-2 text-sm" type="password" value={pw}
            onChange={(e) => setPw(e.target.value)} placeholder="비밀번호" />
          <button className="w-full bg-slate-900 text-white rounded py-2 text-sm">로그인</button>
        </form>
        {err && <p className="text-red-600 text-sm mt-2">{err}</p>}
      </div>
    );
  }

  const s = report?.summary ?? {};
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold">오늘의 추천 경매</h1>
          <p className="text-xs text-slate-500">
            {report?.report_date} · {s.basis ?? ""}
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={doRefresh} className="text-sm border rounded px-3 py-1">새로고침</button>
          <button onClick={logout} className="text-sm text-slate-500">로그아웃</button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {[
          ["전체", s.total_cases],
          ["오늘 입찰", s.today_bid],
          ["이번 주", s.this_week_bid],
          ["신규(24h)", s.new_since_yesterday],
          ["변경(24h)", s.changed_since_yesterday],
        ].map(([label, val]) => (
          <div key={label as string} className="bg-white border rounded-lg p-3">
            <div className="text-xs text-slate-500">{label}</div>
            <div className="text-xl font-bold">{val ?? "-"}</div>
          </div>
        ))}
      </div>

      {loading && <p className="text-sm text-slate-500">불러오는 중…</p>}

      <div className="bg-white border rounded-lg overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-100 text-slate-600">
            <tr>{["사건번호", "지역", "물건", "감정가", "최저가", "할인율", "입찰일", "ROI", "점수"].map((h) => (
              <th key={h} className="text-left px-3 py-2 font-medium">{h}</th>))}</tr>
          </thead>
          <tbody>
            {(report?.items ?? []).map((r: any) => (
              <tr key={r.case_id} className="border-t hover:bg-slate-50">
                <td className="px-3 py-2">
                  <a className="text-blue-600 hover:underline" href={`/case/${r.case_id}`}>{r.case_number}</a>
                </td>
                <td className="px-3 py-2">{r.region}</td>
                <td className="px-3 py-2">{r.property_type}</td>
                <td className="px-3 py-2">{won(r.appraisal_price)}</td>
                <td className="px-3 py-2">{won(r.minimum_bid_price)}</td>
                <td className="px-3 py-2">{r.discount_rate == null ? "-" : `${r.discount_rate}%`}</td>
                <td className="px-3 py-2">{r.bid_date ?? "-"}</td>
                <td className="px-3 py-2">{r.estimated_roi == null ? "-" : `${r.estimated_roi}%`}</td>
                <td className="px-3 py-2 font-semibold">{r.investment_score ?? "-"}</td>
              </tr>
            ))}
            {report && (report.items ?? []).length === 0 && (
              <tr><td colSpan={9} className="px-3 py-6 text-center text-slate-500">
                조건에 맞는 추천 물건이 없습니다. (추천 프로필을 설정해 보세요)
              </td></tr>
            )}
          </tbody>
        </table>
      </div>
      {err && <p className="text-red-600 text-sm">{err}</p>}
      <p className="text-xs text-amber-600">{s.disclaimer}</p>
    </div>
  );
}
