# 경매 데이터 아키텍처 (Adapter/Provider)

이 문서는 **실제 구현된 내용만** 기술한다. 미확정 외부 API를 공식처럼 서술하지 않는다.

## 목표
데이터 제공 방식이 바뀌어도 애플리케이션 전체를 고치지 않고 **Provider 구현체만 교체**한다.
프론트엔드/서비스/DB는 특정 데이터 제공처(court.go.kr 등)를 직접 알지 못한다.

## 계층 흐름 (구현됨)

```
Frontend (Next.js)                     ← 데이터 출처가 mock/실제인지 모른다
   │  /api/* (next.config rewrite proxy)
   ▼
Backend REST API (FastAPI routers)
   │
   ▼
ingest.run_collection()                ← 수집 오케스트레이션
   │
   ▼
AuctionDataProvider (인터페이스)         app/providers/base.py
   ├── MockAuctionProvider             (구현) 샘플 재사용, source=MOCK
   ├── CsvAuctionProvider              (구현) 운영자 CSV
   ├── CourtAuctionProvider            (골격) 공식 접근 확정 후 구현
   └── AggregatorAuctionProvider       (골격) 계약/키 확정 후 구현
   │  search_auctions() → list[NormalizedAuction]  (표준 DTO)
   ▼
Normalizer (app/normalizer.py)         가격(원)/날짜/주소/좌표 정규화, 추정 금지
   │
   ▼
_upsert_case()                          dedup(법원+사건번호+물건번호) + 변경이력
   │
   ▼
PostgreSQL (SQLAlchemy models)          auction_cases / properties / tenants / documents ...
   │
   ▼
Analysis Engine → API 응답
```

## 활성 Provider 선택
- 환경변수 `AUCTION_DATA_PROVIDER=mock|court|aggregator|csv` (기본 `mock`).
- `sample` 은 하위호환으로 `mock` 에 매핑.
- 관리자 API `GET /api/admin/providers` 로 활성/가용 Provider 확인.
- 코드 진입점: `app/providers/registry.py::get_provider()`.

## 수집 실행 & 로그
- `POST /api/admin/collect?provider=<name>` (관리자) → `ingest.run_collection`.
- 결과는 `collection_logs` 에 기록: `provider, requestTime(started_at), responseTime(finished_at),
  success, error_code, itemCount(fetched_count), created/updated/changed/error_count, duration_ms`.
- Provider 계층 오류는 `ProviderError.code` 로 분류되어 로그에 남는다(사용자에겐 안전 메시지만).

## 중복/변경 처리
- 식별자: **(court_name, case_number, item_number)** — Provider 가 달라도 동일 물건 병합.
- 변경 추적 필드: `minimum_bid_price, bid_date, status, failed_bid_count, sale_status`
  → 변경 시 `case_change_history` 에 (field, old, new, changed_at) 저장. 기존 데이터 삭제하지 않음.

## 관련 문서
- Provider 인터페이스/구현: `docs/data-provider.md`
- 표준 데이터 모델: `docs/data-model.md`
- 외부 데이터 소스 현황(사실만): `docs/external-data-sources.md`
- 실 Provider 연결 가이드: `docs/integration-guide.md`
