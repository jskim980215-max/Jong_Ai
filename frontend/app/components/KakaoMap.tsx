"use client";

import { useEffect, useRef, useState } from "react";

export type MapPoint = {
  id: number;
  latitude: number;
  longitude: number;
  label?: string;
  minimum_bid_price?: number | null;
  case_number?: string;
};

declare global {
  interface Window { kakao: any }
}

const KEY = process.env.NEXT_PUBLIC_KAKAO_MAP_KEY || "";

// SDK 스크립트를 한 번만 로드
let sdkPromise: Promise<void> | null = null;
function loadSdk(): Promise<void> {
  if (typeof window === "undefined") return Promise.reject();
  if (window.kakao?.maps) return Promise.resolve();
  if (sdkPromise) return sdkPromise;
  sdkPromise = new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = `https://dapi.kakao.com/v2/maps/sdk.js?appkey=${KEY}&autoload=false`;
    s.async = true;
    s.onload = () => window.kakao.maps.load(() => resolve());
    s.onerror = () => reject(new Error("Kakao SDK load failed"));
    document.head.appendChild(s);
  });
  return sdkPromise;
}

export default function KakaoMap({
  points,
  height = 320,
  level = 5,
}: { points: MapPoint[]; height?: number; level?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!KEY) return;                       // 키 없으면 placeholder 로 대체(아래)
    let cancelled = false;
    loadSdk()
      .then(() => {
        if (cancelled || !ref.current || !points.length) return;
        const { kakao } = window;
        const center = new kakao.maps.LatLng(points[0].latitude, points[0].longitude);
        const map = new kakao.maps.Map(ref.current, { center, level });
        const bounds = new kakao.maps.LatLngBounds();
        points.forEach((p) => {
          const pos = new kakao.maps.LatLng(p.latitude, p.longitude);
          bounds.extend(pos);
          const marker = new kakao.maps.Marker({ position: pos, map });
          const info = new kakao.maps.InfoWindow({
            content: `<div style="padding:6px 10px;font-size:12px">${p.label ?? p.case_number ?? ""}</div>`,
          });
          kakao.maps.event.addListener(marker, "mouseover", () => info.open(map, marker));
          kakao.maps.event.addListener(marker, "mouseout", () => info.close());
          kakao.maps.event.addListener(marker, "click", () => {
            window.location.href = `/case/${p.id}`;
          });
        });
        if (points.length > 1) map.setBounds(bounds);
      })
      .catch(() => setErr("지도를 불러오지 못했습니다."));
    return () => { cancelled = true; };
  }, [points, level]);

  if (!KEY) {
    return (
      <div className="rounded border bg-slate-100 text-slate-500 text-sm p-4" style={{ minHeight: height }}>
        <p className="font-medium mb-2">🗺️ 지도 (카카오 API 키 미설정)</p>
        <p className="text-xs mb-2">
          <code>NEXT_PUBLIC_KAKAO_MAP_KEY</code> 설정 시 실제 지도·마커가 표시됩니다.
        </p>
        <ul className="text-xs space-y-1">
          {points.map((p) => (
            <li key={p.id}>· {p.label ?? p.case_number} — {p.latitude}, {p.longitude}</li>
          ))}
        </ul>
      </div>
    );
  }

  return (
    <div>
      <div ref={ref} style={{ width: "100%", height }} className="rounded border" />
      {err && <p className="text-sm text-red-600 mt-1">{err}</p>}
    </div>
  );
}
