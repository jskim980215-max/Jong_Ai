# STEP 4. 데이터베이스 스키마 (확정)

정의 위치: `backend/app/models.py` (SQLAlchemy). 아래는 요약.

## 유니크 키 / 중복·변경 감지 (STEP 19)
- `auction_cases` 유니크 = **(court_name, case_number, item_number)**
  (Provider 가 달라도 동일 물건 병합되도록 source 를 키에서 제외)
- 재수집 시 upsert → 중복 미생성
- 추적 필드(`minimum_bid_price`, `bid_date`, `status`, `failed_bid_count`) 변경 시
  `case_change_history`에 (field, old, new, changed_at) 기록

## 테이블

### auction_cases (핵심)
`id, source, source_url, verification_status, case_number, court_name, department,
item_number, property_type, property_name, address, sido, sigungu, eupmyeondong,
road_address, jibun, latitude, longitude, appraisal_price, minimum_bid_price, bid_deposit,
bid_date, bid_time, bid_location, distribution_demand_deadline, failed_bid_count,
status, sale_status, special_conditions(JSON), data_version, collected_at,
first_seen_at, last_seen_at, created_at, updated_at`
- 파생: `discount_rate = minimum_bid_price / appraisal_price × 100`

### properties (1:1)
`land_area, building_area, exclusive_area, floor, total_floor, structure,
approval_date, parking, usage, direction`

### tenants (1:N) — 개인정보 최소화(이름 마스킹)
`tenant_name, deposit, monthly_rent, lease_date, fixed_date, move_in_date,
priority_right, distribution_right, source, verification_status`

### documents (1:N)
`document_type, document_url, document_hash, extracted_text, source, created_at`
- 매각물건명세서/현황조사서/감정평가서 등. 원문 URL·출처 항상 보존.

### analysis (1:1)
`estimated_market_price, estimated_acquisition_cost, estimated_tax, estimated_repair_cost,
estimated_total_cost, estimated_sale_price, estimated_profit, estimated_roi,
risk_score, investment_score, analysis_status, breakdown(JSON), analyzed_at`
- `breakdown`에 점수 근거·계산식을 함께 저장(요구사항: 근거 표시).

### case_change_history (STEP 19)
`auction_case_id, field, old_value, new_value, changed_at`

### watchlist
`user_id, auction_case_id, memo, alert_enabled, created_at` · 유니크 (user_id, auction_case_id)

### recommendation_profiles (STEP 11)
`user_id, sido, sigungu, property_types(JSON), max_investment, min_discount_rate,
min_roi, min_failed_bids, min_exclusive_area, max_exclusive_area, alert_enabled`

### collection_logs (STEP 20 관리자)
`collector, started_at, finished_at, fetched_count, created_count, updated_count,
changed_count, error_count, status, message`

### users
`email(unique), hashed_password(bcrypt), is_admin, created_at`

> 운영 마이그레이션은 Alembic 권장(MVP는 `Base.metadata.create_all`).
