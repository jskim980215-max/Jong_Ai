# 대한민국 법원 경매물건 자동 수집·분석 앱 (MVP)

법원 경매물건을 **합법적 데이터 소스 우선** 원칙으로 수집·정규화하고, 검색·투자점수·
수익성(ROI)·권리분석 보조·추천·알림까지 제공하는 웹 애플리케이션.

> ⚠️ **중요**: 첫 단계는 코딩이 아니라 조사였습니다.
> 조사 결과는 **[docs/DATA_SOURCE_RESEARCH.md](docs/DATA_SOURCE_RESEARCH.md)** 를 먼저 읽으세요.
> 요약: 개별 경매물건 **무료 공식 Open API는 확인되지 않음**. 합법 경로는
> (A) 대법원(법원행정처) 정식 데이터 제공 협의, (B) 라이선스 Aggregator API.
> 본 MVP는 **라벨링된 SAMPLE 데이터**를 기본 소스로 쓰고, 합법 소스 확보 시
> **수집 어댑터만 교체**하도록 설계했습니다. (직접 크롤링은 구현하지 않음)

## 원칙 (코드에 반영됨)
- 추측 금지 · 출처 없는 데이터 미사용 → 불명확 값은 `None`/`"확인 필요"`
- 권리관계 **자동 확정 금지** → 권리분석은 보조, 최종 판단은 사용자·원문서
- 모든 분석에 **근거(breakdown)**, 모든 가격계산에 **계산식(formula)**, 모든 외부데이터에 **출처·라벨**
- 크롤링 제한 우회 안 함 · 개인정보 최소수집(임차인명 마스킹)

## 데이터 Provider (어댑터)
데이터 소스는 **교체 가능한 Provider** 로 분리되어 있다. 앱 코드는 특정 제공처를 모른다.
환경변수로 선택: `AUCTION_DATA_PROVIDER=mock|court|aggregator|csv` (기본 `mock`).
- `mock`(구현) 샘플 재사용 · `csv`(구현) · `court`/`aggregator`(골격, 공식 접근·계약 확정 후 구현)
- 상세: [docs/auction-data-architecture.md](docs/auction-data-architecture.md) ·
  [docs/data-provider.md](docs/data-provider.md) ·
  [docs/data-model.md](docs/data-model.md) ·
  [docs/external-data-sources.md](docs/external-data-sources.md) ·
  [docs/integration-guide.md](docs/integration-guide.md)

## 문서
- 데이터소스 조사: [docs/DATA_SOURCE_RESEARCH.md](docs/DATA_SOURCE_RESEARCH.md) (STEP 1–3)
- DB 스키마: [docs/SCHEMA.md](docs/SCHEMA.md) (STEP 4)
- 아키텍처: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (STEP 5)

## 빠른 시작 (백엔드)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head           # DB 마이그레이션(운영 권장) — 미설정 시 SQLite 폴백
python -m seed                 # 샘플 수집 + 데모 관리자(admin@example.com / admin1234)
uvicorn app.main:app --reload  # http://localhost:8000/docs (Swagger)
pytest                         # 전체 44 tests
```
운영 DB는 PostgreSQL: `.env`에 `DATABASE_URL=postgresql+psycopg2://...` 설정(미설정 시 SQLite 폴백).
스키마 변경은 **Alembic**으로 관리: `alembic revision --autogenerate -m "..."` → `alembic upgrade head`.

### 일일 리포트 (오늘의 추천 경매)
- 프론트 `/report` 화면(상단 네비 '일일 리포트') — 로그인 후 **오늘의 추천 경매**를 표로 확인.
- API: `GET /api/reports/daily`(없으면 생성·하루 1회 멱등), `POST /api/reports/daily/refresh`,
  `GET /api/reports/daily/history`. 프로필 설정 시 조건 기반 추천, 없으면 투자점수 상위.
- 자동화: `services/daily_report.generate_for_all_users(db)` 를 스케줄러(cron/Celery)로 매일 호출하면
  전 사용자 리포트를 미리 생성. (미연동 시에도 화면 열 때 당일 1회 생성됨)

### 실거래가(국토교통부) 연동
`.env`에 `MOLIT_API_KEY`(공공데이터포털 발급) 설정 시 `MolitTransactionProvider`가 활성화된다.
미설정 시 실거래/가격비교는 `PENDING_EXTERNAL_APPROVAL` 상태로 안전하게 빈값 처리된다.
관련 API: `GET /api/auctions/{id}/transactions`, `/price-comparison`, `/api/auctions/map`.

## 프런트엔드 (최소)
```bash
cd frontend
npm install
API_BASE=http://localhost:8000 npm run dev   # http://localhost:3000
```
- `/` 대시보드(카드/테이블 + 통계), `/case/[id]` 상세(투자점수 근거·ROI·권리분석·AI·체크리스트)

## Docker
```bash
docker compose up --build   # postgres + backend (seed 포함)
```

## 주요 API
| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/auctions` | 검색/필터(지역·종류·가격·할인율·유찰·면적·일정, 정렬) |
| GET | `/api/auctions/{id}` | 상세(권리분석·AI·수익성·변경이력·현장체크) |
| POST | `/api/auctions/{id}/profit` | 사용자 입력 기반 수익성/ROI 재계산(계산식 포함) |
| POST | `/api/auth/register` · `/api/auth/login` | 회원가입/로그인(JWT) |
| GET/POST/DELETE | `/api/watchlist` | 관심물건 |
| PUT | `/api/recommend/profile` · GET `/api/recommend/today` | 투자조건·오늘의 추천 |
| POST | `/api/recommend/scan` | 조건충족 시 알림 발송 |
| POST | `/api/admin/collect` · GET `/api/admin/{status,logs,changes}` | 관리자 수집/로그/변경 |

## 개발 단계 (Phase) 대비 현황
- ✅ Phase 1 데이터 조사 · 2 스키마 · 3 수집(어댑터+샘플) · 4 검색/필터 · 5 상세
- ✅ Phase 6 수익성/ROI · 7 권리분석 보조 · 8 AI(규칙기반) · 9 추천 · 10 알림(웹/이메일)
- ⏳ Phase 11 배포(AWS) · 실 데이터 어댑터 · 지도/실거래 연동 · 카카오/텔레그램/푸시
