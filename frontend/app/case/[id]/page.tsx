import { getCase, won } from "../../lib/api";

export const dynamic = "force-dynamic";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="bg-white border rounded-lg p-4">
      <h2 className="font-semibold mb-2">{title}</h2>
      {children}
    </section>
  );
}

export default async function CaseDetail({ params }: { params: { id: string } }) {
  let c: any;
  try {
    c = await getCase(Number(params.id));
  } catch {
    return <p>물건을 불러오지 못했습니다. 백엔드 실행 여부를 확인하세요.</p>;
  }

  const a = c.analysis ?? {};
  const bd = a.breakdown?.investment_breakdown ?? {};

  return (
    <div className="space-y-4">
      <a href="/" className="text-blue-600 text-sm">← 목록으로</a>
      <h1 className="text-xl font-bold">
        {c.case_number} · {c.property_type} <span className="text-sm text-amber-600">({c.verification_status})</span>
      </h1>

      <Section title="기본정보">
        <ul className="text-sm grid grid-cols-2 gap-1">
          <li>법원: {c.court_name ?? "확인 필요"} {c.department}</li>
          <li>소재지: {c.address ?? "확인 필요"}</li>
          <li>감정가: {won(c.appraisal_price)}</li>
          <li>최저매각가격: {won(c.minimum_bid_price)}</li>
          <li>할인율: {c.discount_rate == null ? "확인 필요" : `${c.discount_rate}%`}</li>
          <li>입찰일: {c.bid_date ?? "확인 필요"} {c.bid_time}</li>
          <li>유찰: {c.failed_bid_count}회</li>
          <li>진행상태: {c.status ?? "확인 필요"}</li>
        </ul>
      </Section>

      <Section title={`투자 참고점수 ${a.investment_score ?? "-"}점 (근거)`}>
        <ul className="text-sm space-y-1">
          {Object.entries(bd).map(([k, v]: any) => (
            <li key={k}>· {k}: <b>{v.score}/{v.max}</b> — {v.reason}</li>
          ))}
        </ul>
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
