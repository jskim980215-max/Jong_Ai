import { getCase, getPriceComparison, getTransactions, won } from "../../lib/api";
import KakaoMap from "../../components/KakaoMap";

export const dynamic = "force-dynamic";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="bg-white border rounded-lg p-4">
      <h2 className="font-semibold mb-2">{title}</h2>
      {children}
    </section>
  );
}

async function safe<T>(p: Promise<T>): Promise<T | null> {
  try { return await p; } catch { return null; }
}

export default async function CaseDetail({ params }: { params: { id: string } }) {
  const id = Number(params.id);
  let c: any;
  try {
    c = await getCase(id);
  } catch {
    return <p>물건을 불러오지 못했습니다. 백엔드 실행 여부를 확인하세요.</p>;
  }
  // 실거래/시세비교는 실패해도 페이지가 깨지지 않도록 안전 처리
  const tx = await safe(getTransactions(id));
  const pc = await safe(getPriceComparison(id));
  const comp = pc?.comparison ?? null;

  const a = c.analysis ?? {};
  const bd = a.breakdown?.investment_breakdown ?? {};

  return (
    <div className="space-y-4">
      <a href="/" className="text-blue-600 text-sm">← 목록으로</a>
      <h1 className="text-xl font-bold">
        {c.case_number} · {c.property_type} <span className="text-sm text-amber-600">({c.verification_status})</span>
      </h1>

      <Section title="기본정보">
        <ul className="text-sm grid grid-cols-1 sm:grid-cols-2 gap-1">
          <li>법원: {c.court_name ?? "확인 필요"} {c.department}</li>
          <li>사건명: {c.case_name ?? "확인 필요"}</li>
          <li className="sm:col-span-2">소재지: {c.address ?? "확인 필요"}</li>
          <li>물건종류: {c.property_type ?? "확인 필요"}</li>
          <li>물건명: {c.property_name ?? "확인 필요"}</li>
        </ul>
      </Section>

      <Section title="가격">
        <ul className="text-sm grid grid-cols-1 sm:grid-cols-2 gap-1">
          <li>감정가: {won(c.appraisal_price)}</li>
          <li>최저매각가격: {won(c.minimum_bid_price)}</li>
          <li>입찰보증금: {won(c.bid_deposit)}</li>
          <li>할인율(최저가율): {c.discount_rate == null ? "확인 필요" : `${c.discount_rate}%`}</li>
          <li>최근 실거래 평균: {comp?.recent_avg_price ? won(comp.recent_avg_price) : "데이터 없음"}</li>
        </ul>
      </Section>

      <Section title="일정">
        <ul className="text-sm grid grid-cols-1 sm:grid-cols-2 gap-1">
          <li>매각기일: {c.bid_date ?? "확인 필요"} {c.bid_time}</li>
          <li>최초매각기일: {c.first_bid_date ?? "확인 필요"}</li>
          <li>매각결정기일: {c.sale_decision_date ?? "확인 필요"}</li>
          <li className="text-red-600">배당요구종기: {c.distribution_demand_deadline ?? "확인 필요"}</li>
          <li>유찰: {c.failed_bid_count}회</li>
          <li>진행상태: {c.status ?? "확인 필요"}</li>
        </ul>
      </Section>

      <Section title="지도 / 위치">
        {c.latitude != null && c.longitude != null ? (
          <div className="text-sm space-y-2">
            <p className="text-slate-500">좌표: {c.latitude}, {c.longitude}</p>
            <KakaoMap
              points={[{
                id: c.id, latitude: c.latitude, longitude: c.longitude,
                label: `${c.case_number} · ${c.property_name ?? c.property_type ?? ""}`,
                case_number: c.case_number,
              }]}
              height={280}
            />
          </div>
        ) : (
          <p className="text-sm text-slate-500">
            좌표 미확보 — 지오코딩 연동 후 표시됩니다(주소 임의 좌표 생성 안 함).
          </p>
        )}
      </Section>

      <Section title="실거래가 (국토교통부)">
        {!tx || tx.status === "UNAVAILABLE" ? (
          <p className="text-sm text-amber-600">{tx?.note ?? "실거래 데이터를 불러오지 못했습니다."}</p>
        ) : tx.count === 0 ? (
          <p className="text-sm text-slate-500">
            {tx.provider_state === "PENDING_EXTERNAL_APPROVAL"
              ? "국토부 실거래가 API 미연동(MOLIT_API_KEY 필요) — 데이터 없음"
              : "인접 실거래 데이터 없음"}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-100 text-slate-600">
                <tr>{["거래일", "건물명", "전용면적", "층", "거래금액"].map((h) => (
                  <th key={h} className="text-left px-2 py-1 font-medium">{h}</th>))}</tr>
              </thead>
              <tbody>
                {tx.items.slice(0, 10).map((t: any, i: number) => (
                  <tr key={i} className="border-t">
                    <td className="px-2 py-1">{t.deal_date ?? "-"}</td>
                    <td className="px-2 py-1">{t.building_name ?? "-"}</td>
                    <td className="px-2 py-1">{t.exclusive_area ?? "-"}㎡</td>
                    <td className="px-2 py-1">{t.floor ?? "-"}</td>
                    <td className="px-2 py-1">{won(t.deal_price)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-xs text-slate-400 mt-1">출처: 국토교통부 실거래가 · Provider {tx.provider}</p>
          </div>
        )}
      </Section>

      <Section title="가격비교 (참고용)">
        {comp && comp.transaction_count > 0 ? (
          <ul className="text-sm space-y-1">
            <li>기준: {comp.basis} · 실거래 {comp.transaction_count}건</li>
            <li>감정가: {won(comp.appraisal_price)}</li>
            <li>최저입찰가: {won(comp.minimum_bid_price)}</li>
            <li>최근 실거래 평균/최저/최고: {won(comp.recent_avg_price)} / {won(comp.recent_min_price)} / {won(comp.recent_max_price)}</li>
            {comp.bid_to_market_ratio != null && (
              <li className="font-semibold">
                실거래 대비 입찰가 수준: {comp.bid_to_market_ratio}%
                <span className="text-xs text-slate-500"> ({comp.ratio_formula})</span>
              </li>
            )}
            <li className="text-xs text-amber-600">{comp.disclaimer}</li>
          </ul>
        ) : (
          <p className="text-sm text-slate-500">{comp?.note ?? "실거래 데이터 없음 — 비교 불가(참고용)"}</p>
        )}
      </Section>

      <Section title={`투자 참고점수 ${a.investment_score ?? "-"}점 (근거)`}>
        <ul className="text-sm space-y-1">
          {Object.entries(bd).map(([k, v]: any) => (
            <li key={k}>· {k}: <b>{v.score}/{v.max}</b> — {v.reason}</li>
          ))}
        </ul>
      </Section>

      <Section title="예상 낙찰가 시나리오 (추정 · 실제 낙찰가 아님)">
        {c.bid_estimates?.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-100 text-slate-600"><tr>
                {["시나리오", "예상 낙찰가", "감정가 대비", "근거"].map((h) => (
                  <th key={h} className="text-left px-2 py-1 font-medium">{h}</th>))}
              </tr></thead>
              <tbody>
                {c.bid_estimates.map((b: any) => (
                  <tr key={b.scenario} className="border-t">
                    <td className="px-2 py-1 font-medium">
                      {b.scenario === "conservative" ? "보수적" : b.scenario === "base" ? "기준" : "공격적"}
                    </td>
                    <td className="px-2 py-1">{won(b.estimated_price)}</td>
                    <td className="px-2 py-1">{b.rate_vs_appraisal}%</td>
                    <td className="px-2 py-1 text-xs text-slate-500">{b.basis}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-slate-500">감정가/최저가 데이터 부족 — 확인 필요</p>
        )}
      </Section>

      <Section title="예상 수익성 (예상치 · 실제 비용 확인 필요)">
        <ul className="text-sm space-y-1">
          <li>예상 총투자금: {won(a.estimated_total_cost)}</li>
          <li>예상 매도가: {won(a.estimated_sale_price)}</li>
          <li>예상 수익: {won(a.estimated_profit)}</li>
          <li>예상 ROI: {a.estimated_roi == null ? "확인 필요" : `${a.estimated_roi}%`}</li>
        </ul>
      </Section>

      <Section title="AI 분석 (보조 참고용 · 확정 아님)">
        <p className="text-sm font-medium">{c.ai_summary?.one_line}</p>
        <div className="grid grid-cols-2 gap-3 mt-2 text-sm">
          <div><b>장점</b><ul>{c.ai_summary?.pros?.map((p: string, i: number) => <li key={i}>· {p}</li>)}</ul></div>
          <div><b>위험요소</b><ul>{c.ai_summary?.risks?.map((p: string, i: number) => <li key={i}>· {p}</li>)}</ul></div>
        </div>
        <p className="text-xs text-amber-600 mt-2">{c.ai_summary?.disclaimer}</p>
      </Section>

      <Section title="권리분석 보조 (자동 확정 아님)">
        <ul className="text-sm grid md:grid-cols-2 gap-1">
          {c.rights_checklist?.map((i: any) => (
            <li key={i.item}>
              <span className={i.status === "확인 필요" ? "text-slate-500" : "text-red-600 font-medium"}>
                [{i.status}]
              </span>{" "}{i.item}
            </li>
          ))}
        </ul>
      </Section>

      <Section title="반드시 확인할 것">
        <ol className="text-sm list-decimal list-inside">
          {c.ai_summary?.must_check?.map((m: string, i: number) => <li key={i}>{m}</li>)}
        </ol>
      </Section>

      <Section title="현장조사 체크리스트">
        <ul className="text-sm list-disc list-inside">
          {c.site_visit_checklist?.map((m: string, i: number) => <li key={i}>{m}</li>)}
        </ul>
      </Section>

      {c.changes?.length > 0 && (
        <Section title="변경 이력">
          <ul className="text-sm">
            {c.changes.map((ch: any, i: number) => (
              <li key={i}>{ch.field}: {ch.old_value} → {ch.new_value} ({ch.changed_at?.slice(0, 10)})</li>
            ))}
          </ul>
        </Section>
      )}
    </div>
  );
}
