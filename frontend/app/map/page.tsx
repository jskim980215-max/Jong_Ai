import { getMapPoints, won } from "../lib/api";
import KakaoMap, { type MapPoint } from "../components/KakaoMap";

export const dynamic = "force-dynamic";

export default async function MapPage() {
  let data: any = { points: [], count: 0, note: "" };
  try {
    data = await getMapPoints();
  } catch {
    return <p className="text-sm">지도 데이터를 불러오지 못했습니다. 백엔드 실행 여부를 확인하세요.</p>;
  }

  const points: MapPoint[] = (data.points ?? []).map((p: any) => ({
    id: p.id, latitude: p.latitude, longitude: p.longitude,
    case_number: p.case_number,
    label: `${p.case_number} · ${p.property_type ?? ""} · 최저 ${won(p.minimum_bid_price)}`,
    minimum_bid_price: p.minimum_bid_price,
  }));

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold">경매물건 지도</h1>
        <p className="text-xs text-slate-500">좌표가 확보된 물건 {data.count}건 · 마커 클릭 시 상세로 이동</p>
      </div>
      {points.length ? (
        <KakaoMap points={points} height={520} level={9} />
      ) : (
        <p className="text-sm text-slate-500">
          좌표가 있는 물건이 없습니다. (지오코딩 연동 후 확대 — 좌표를 임의 생성하지 않습니다)
        </p>
      )}
      <p className="text-xs text-slate-400">{data.note}</p>
    </div>
  );
}
