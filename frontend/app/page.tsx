import { searchAuctions, won, type CaseSummary } from "./lib/api";

export const dynamic = "force-dynamic";

async function safeSearch(qs: string): Promise<CaseSummary[]> {
  try {
    return await searchAuctions(qs);
  } catch {
    return [];
  }
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-white rounded-lg border p-4">
      <div className="text-xs text-slate-500">{label}</div>
      <div className="text-2xl font-bold">{value}</div>
    </div>
  );
}

export default async function Dashboard() {
  const all = await safeSearch("?sort=score");
  const thisWeek = await safeSearch("?schedule=this_week");

  if (all.length === 0) {
    return (
      <div className="bg-white border rounded-lg p-6 text-center">
        <p className="font-semibold">잠시만요 — 서버를 깨우는 중일 수 있어요 ☕</p>
        <p className="text-sm text-slate-600 mt-2">
          무료 서버는 한동안 사용이 없으면 잠들어서, 첫 접속 시 30~50초 걸릴 수 있어요.<br />
          <b>잠시 후 새로고침</b>하면 경매물건 목록이 나타납니다.
        </p>
        <a href="/" className="inline-block mt-4 text-sm bg-slate-900 text-white rounded px-4 py-2">새로고침</a>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Stat label="전체 물건" value={all.length} />
        <Stat label="이번 주 입찰" value={thisWeek.length} />
        <Stat label="최고 투자점수" value={all[0]?.investment_score ?? "-"} />
        <Stat label="데이터 출처" value="SAMPLE" />
      </div>

      <div className="bg-white border rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-100 text-slate-600">
            <tr>
              {["사건번호", "지역", "물건", "감정가", "최저가", "할인율", "입찰일", "점수"].map((h) => (
                <th key={h} className="text-left px-3 py-2 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {all.map((c) => (
              <tr key={c.id} className="border-t hover:bg-slate-50">
                <td className="px-3 py-2">
                  <a className="text-blue-600 hover:underline" href={`/case/${c.id}`}>{c.case_number}</a>
                </td>
                <td className="px-3 py-2">{c.sido} {c.sigungu}</td>
                <td className="px-3 py-2">{c.property_type}</td>
                <td className="px-3 py-2">{won(c.appraisal_price)}</td>
                <td className="px-3 py-2">{won(c.minimum_bid_price)}</td>
                <td className="px-3 py-2">{c.discount_rate == null ? "확인 필요" : `${c.discount_rate}%`}</td>
                <td className="px-3 py-2">{c.bid_date ?? "확인 필요"}</td>
                <td className="px-3 py-2 font-semibold">{c.investment_score ?? "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-slate-500">
        ※ 모든 수치는 SAMPLE 데이터 기반 예상치이며 공식 정보가 아닙니다. 권리관계·비용은 원문서로 직접 확인하세요.
      </p>
    </div>
  );
}
