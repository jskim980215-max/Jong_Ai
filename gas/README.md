# GAS 실거래 수집기 (무료 스케줄러)

국토부 아파트 매매 실거래가(**공식·무료 API**)를 하루 1회 받아, 백엔드
`POST /api/admin/transactions/bulk` 로 보내 캐시(`market_transactions`)에 적재한다.
사용자 웹 요청과 분리된 배치라 콜드스타트/외부호출 부담을 줄인다. **크롤링 아님.**

## 설치
1. https://script.google.com → 새 프로젝트
2. `collectMolit.gs`, `util.gs` 내용을 붙여넣기
3. **프로젝트 설정 → 스크립트 속성**에 추가:
   | 키 | 값 |
   |---|---|
   | `MOLIT_KEY` | 공공데이터포털 서비스키(디코딩 키) |
   | `BACKEND` | 예: `https://auction-backend-kmbh.onrender.com` |
   | `ADMIN_EMAIL` / `ADMIN_PW` | 백엔드 관리자 계정 |
   | `LAWD_LIST` | 법정동코드 앞5자리 CSV. 예: `11680,27260,41287` |
4. **트리거 추가**: `collectMolit` 를 시간 기반(하루 1회) 트리거로 설정.
   - 함수 한 번 수동 실행 → 권한 승인(스크립트가 UrlFetch 사용).

## 동작
- 각 지역별로 이번 달 실거래를 조회 → 정제(만원→원, 날짜, 법정동) → 백엔드로 배치 전송.
- 백엔드가 `dedup_key`로 중복 제거하며 저장. 재실행해도 중복 안 쌓임.
- 물건 상세페이지의 실거래/시세비교가 **캐시 우선**으로 조회됨(외부 API 최소화).

## 한도(확인 필요)
- GAS 실행시간/UrlFetch/트리거 총시간 한도가 있음 →
  https://developers.google.com/apps-script/guides/services/quotas
- 지역이 많으면 `LAWD_LIST`를 나눠 여러 트리거로 분산(배치).

## 주의
- 법원 경매물건 자체는 무료 공식 API가 없어 이 수집기로 가져오지 않는다.
  경매물건은 사람이 확인 후 `POST /api/admin/auctions` 로 입력한다.
