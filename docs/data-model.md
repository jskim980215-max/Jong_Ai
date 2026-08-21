# 표준 경매 데이터 모델

두 층위로 존재한다.
1. **전송 DTO** `NormalizedAuction` (`app/providers/base.py`) — Provider 출력/파이프라인 입력.
2. **영속 모델** `AuctionCase` 등 (`app/models.py`) — DB 스키마.

Provider는 DTO를 만들고, `to_ingest_dict()` 로 변환되어 영속 모델에 upsert된다.

## NormalizedAuction (표준 DTO) 필드

식별: `case_number, item_number, court_name, department, property_type, property_name`
가격(원): `appraisal_price, minimum_bid_price, bid_deposit`
주소/좌표: `address, sido, sigungu, eupmyeondong, road_address, jibun, latitude, longitude`
일정/상태: `bid_date, bid_time, bid_location, distribution_demand_deadline, failed_bid_count,
status, sale_status, special_conditions[]`
하위: `property_(NormalizedProperty), tenants[](NormalizedTenant), documents[](NormalizedDocument)`
출처: `source, source_url, verification_status, collected_at, data_version`

### NormalizedProperty
`land_area, building_area, exclusive_area, floor, total_floor, structure, approval_date,
parking, usage, direction`

### NormalizedTenant (개인정보 최소화)
`tenant_name(마스킹), deposit, monthly_rent, lease_date, fixed_date, move_in_date,
priority_right(대항력·확인필요), distribution_right(우선변제권·확인필요), verification_status`

### NormalizedDocument
`document_type(매각물건명세서/현황조사서/감정평가서/기타), document_url, source`

## 정규화 규칙 (`app/normalizer.py`)
- **가격**: 콤마/`원` 제거 후 정수(원). 파싱 불가 → `None`(추정 금지).
- **날짜**: `%Y-%m-%d`, `%Y.%m.%d`, `%Y/%m/%d` 허용 → `date`. 불가 → `None`.
- **주소**: `sido/sigungu` 미제공 시 주소 앞부분에서 추출. 지오코딩(lat/lng)은 미제공 시 `None`.
- **타임존**: 저장은 UTC(naive) 기준(`datetime.utcnow`), 표시 시 KST 변환은 프론트 책임.
  (실 Provider 연동 시 응답 시각을 UTC로 통일 저장.)
- 공식 데이터에 없는 필드는 **절대 임의 생성하지 않는다.**

## 영속 모델 핵심 (`app/models.py`)
- `auction_cases`: 위 식별/가격/주소/좌표/일정/상태 + `data_version, collected_at,
  first_seen_at, last_seen_at, created_at, updated_at`.
  유니크 = **(court_name, case_number, item_number)**.
- `properties(1:1)`, `tenants(1:N)`, `documents(1:N)`, `analysis(1:1)`,
  `case_change_history(1:N)`, `watchlist`, `recommendation_profiles`, `collection_logs`, `users`.
- 상세 스키마: `docs/SCHEMA.md`.

## 파생 지표
- 할인율(최저가율) = `minimum_bid_price / appraisal_price × 100` (계산, 저장 안 함).
