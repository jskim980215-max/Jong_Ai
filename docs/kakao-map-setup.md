# 카카오 지도 연동 가이드

경매물건 좌표를 지도에 마커로 표시하고, 마커 클릭 시 상세페이지로 이동한다.

## 구현 현황
- `frontend/app/components/KakaoMap.tsx` — Kakao Maps SDK 로더 + 마커 렌더(클릭→`/case/{id}`).
- `frontend/app/map/page.tsx` — 전체 물건 지도(`GET /api/auctions/map`).
- 상세페이지 `지도 / 위치` 섹션 — 단일 물건 마커.
- **키가 없으면** 지도 대신 좌표 목록 placeholder 를 표시(오류 없이 graceful).
- 좌표는 확보된 물건만 표시 — 주소에서 임의 좌표를 생성하지 않는다(추정 금지).

## 키 발급 (무료)
1. https://developers.kakao.com 로그인 → **내 애플리케이션** → 애플리케이션 추가
2. **앱 키** 탭에서 **JavaScript 키** 복사
3. **플랫폼 → Web** 에 사용할 도메인 등록 (예: `http://localhost:3000`, 배포 도메인)
4. (지도는 JavaScript 키 사용. REST 키 아님)

## 적용
`frontend/.env.local` 에 추가 후 재시작:
```
NEXT_PUBLIC_KAKAO_MAP_KEY=발급받은_자바스크립트_키
API_BASE=http://localhost:8000
```
```bash
cd frontend && npm run dev   # http://localhost:3000/map
```

## 좌표 채우기 (지오코딩)
현재 샘플 물건 일부에만 좌표가 있다. 실물건에는 좌표가 없을 수 있으므로,
`GeocodingProvider`(주소→좌표)를 구현해 수집 시 채우면 지도에 자동 반영된다.
- 후보: 카카오 로컬 REST(주소 검색), 네이버 지오코딩 등. **API 키·이용약관·과금 확인 필요.**
- 키는 backend 환경변수로만(프론트 노출 금지), 호출은 backend 에서.
