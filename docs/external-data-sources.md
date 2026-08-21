# 외부 데이터 소스 현황

> ⚠️ 이 문서는 **조사로 확인된 사실만** 담는다(기준일 2026-08-21).
> 확인되지 않은 API는 공식 정보처럼 서술하지 않는다. 상세 근거는 `docs/DATA_SOURCE_RESEARCH.md`.

## 1. 대한민국 법원 경매정보 — `courtauction.go.kr`
- 운영: 대법원/법원행정처. 화면 열람은 공개(로그인 불필요).
- 기술: WebSquare 기반 SPA(내부 AJAX). **개별 물건 공개 오픈 API는 확인되지 않음.**
- 조사 시 `robots.txt` HTTP 503 반환(자동접근에 방어적).
- **자동 수집 허용 여부: 미확인 → 크롤링 미구현.** 국내 판례상 robots/약관 미준수 수집은 법적 리스크.
- 상태: `CourtAuctionProvider` **골격만**. 진행 전 확인 필요 항목:
  - [DATA ACCESS REQUIRED] 경매물건 제공/오픈API 개방 여부 (`publicapi@scourt.go.kr`)
  - [LEGAL/TERMS REVIEW REQUIRED] 이용약관·자동화 허용범위·상업적 이용·개인정보 제한
  - [IMPLEMENTATION REQUIRED] 확정 방식에 맞춘 파서/정규화

## 2. 사법정보공유포털 — `openapi.scourt.go.kr`
- 대법원 공식 Open API 포털(회원가입→신청→승인→키). 사건조회 중심.
- **경매물건 목록/상세 개방 여부: 확인 필요**(안내상 "오픈API 추후 업데이트").

## 3. 공공데이터포털 — `data.go.kr`
- 법원경매 관련은 **집계 통계**(지역별/연도별/용도별 매각통계 등)만 확인. 개별 물건 아님.
- 용도: 시장 단위 분석 보조. 개별 물건 수집 소스로는 부적합.

## 4. 민간 Aggregator (예: CODEF 등)
- 스크래핑 가공 데이터를 **유료 API**로 제공하는 사업자 존재.
- 이용 시 **업체 약관/재판매·캐싱 허용범위/과금** 확인 필요.
- 상태: `AggregatorAuctionProvider` **골격만**(엔드포인트/스키마 미확정).
  - [API KEY REQUIRED] `AGGREGATOR_BASE_URL`, `AGGREGATOR_API_KEY`
  - [LEGAL/TERMS REVIEW REQUIRED] / [IMPLEMENTATION REQUIRED]

## 5. 실거래가 / 지도 (확장 예정)
- 실거래가: 국토교통부 실거래가 공개 API 등 후보. **서비스키·이용범위 확인 필요**(미연동).
- 지오코딩/지도: 카카오/네이버 등. **API 키·약관·과금 확인 필요**(미연동).
- 상태: `TransactionDataProvider`, `GeocodingProvider` 인터페이스 + Mock(빈값) 만 존재.

## 요약
| 소스 | 개별물건 공식 무료 API | 현재 코드 상태 |
|---|---|---|
| courtauction.go.kr | ❌ 미확인 | Court 골격(미구현) |
| openapi.scourt.go.kr | ❓ 확인 필요 | 미착수 |
| data.go.kr | ❌(통계만) | 미착수(보조지표 후보) |
| 민간 Aggregator | ⭕ 유료·계약 | Aggregator 골격(미구현) |
