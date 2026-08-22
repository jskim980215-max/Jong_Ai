# 무료 운영 아키텍처 & 개발 로드맵

> 이 문서는 이미 구현된 본 저장소(FastAPI + Next.js + PostgreSQL + Provider 어댑터)를
> **크게 갈아엎지 않고** 최대한 무료로 운영하기 위한 계획이다.
> 확인되지 않은 요금/한도는 단정하지 않고 "확인 필요 + 공식 문서 링크"로 표기한다.

## 0. 지금 저장소에 "이미 구현된 것" (다시 만들지 말 것)
- 수집 어댑터 계층: `backend/app/providers/` (Mock/CSV/Court/Aggregator + 표준 DTO)
- 국토부 실거래가 **실연동**: `providers/molit.py` (공식 API, 키로 동작 검증됨)
- 정규화/중복제거/변경감지: `normalizer.py`, `ingest.py`(유니크키 법원+사건+물건)
- 분석 엔진(근거 표시): `analysis/engine.py`(할인율·투자점수 breakdown·ROI), `analysis/rights.py`(권리 체크리스트·위험도, 확정판단 금지)
- 시세비교 서비스/엔드포인트: `services/market.py`, `/api/auctions/{id}/{transactions,price-comparison}`
- **수동 물건 등록 API**: `POST /api/admin/auctions` (사람이 확인한 물건 직접 입력)
- 마이그레이션: Alembic / 배포: `render.yaml`(Render 블루프린트)
→ **새 계획은 이 위에 "무료 인프라 안정화 + GAS 수집 스케줄러 + provenance"를 얹는 것이다.**

---

## 1. 결론 — 가장 추천하는 무료 구조

```
[공식 데이터 소스]                         [스케줄러]           [저장]            [분석]              [표시]
 · 국토부 실거래가 API(무료·공식)   →   GAS 시간트리거  →   무료 Postgres   →   FastAPI 분석엔진  →  Next.js(Vercel)
 · 공공데이터포털 데이터셋(무료)    →   (수집·정제)     →   (Supabase/Neon) →   (사전계산·캐시)   →  사용자
 · 경매물건: 무료 공식 API 없음     →   수동/승인/유료  ─┘        │                    │
   → 사람이 확인 → /api/admin/auctions                      변경감지·provenance   /api/* (읽기 위주)
```

**핵심 3가지 변경(최소 침습):**
1. **DB: Render 무료 Postgres(90일 만료) → Supabase 또는 Neon 무료 Postgres**로 이전.
   코드 변경 없음 — `DATABASE_URL` 환경변수만 교체(SQLAlchemy 그대로). *(무료 한도·정책은 확인 필요)*
2. **프론트: Render → Vercel**로 이전. Next.js 네이티브라 **콜드스타트 사실상 없음**, 무료. `API_BASE`만 설정.
3. **수집: GAS 시간 트리거**가 국토부/공공데이터를 받아 **정제 후 백엔드 `/api/admin/*`로 POST** 또는 Sheets 스테이징. 사용자 요청과 수집을 완전히 분리.

> 백엔드(FastAPI)는 유지. 무료 호스팅의 콜드스타트는 (a) 읽기 화면을 **사전계산 결과+캐시**로 처리하고 (b) 수집을 GAS로 분리해 **웹 요청 경로에서 무거운 작업을 없애서** 체감을 줄인다. 항상 빠름이 필요해지면 §7 유료 전환.

---

## 2. Google Apps Script(GAS)를 어디까지 쓸 것인가

### A. GAS + Google Sheets **만으로** 가능 (무료로 충분)
- **시간 기반 수집 스케줄러**(cron 대체): 하루 1~2회 트리거
- **국토부 실거래가 API 호출**(UrlFetchApp) → 정제 → Sheets 스테이징 저장
- **공공데이터포털 데이터셋** 수집/가공
- **중복 제거·기초 정제**(법정동코드/금액/날짜 표준화)
- **관리자 로그/대시보드**를 Sheets로 열람
- **알림**: GmailApp(이메일) 무료 발송

### B. GAS + 무료 DB/서버 **조합**이 필요
- 표준 스키마 저장·검색·조인(경매물건 × 실거래 × 분석) → **Postgres**가 적합
- 투자점수/ROI/시나리오 낙찰가 등 **분석 계산** → 이미 FastAPI `analysis/`에 구현됨. GAS는 "트리거+수집", 계산은 백엔드가 담당(역할 분리)
- 다중 사용자 인증/관심물건/추천 → 백엔드 + DB

### C. 무료 환경에서 **현실적으로 어려움**
- 대량·실시간 크롤링, 대용량 이미지/PDF 저장, 상시 무중단(콜드스타트 0), 초저지연 다중동시접속

### D. **공식 API/허가가 반드시 필요한 데이터**
- **법원 경매물건 상세**(개별 물건) — 무료 공식 API **없음** → 대법원 데이터 제공 협의(`publicapi@scourt.go.kr`) 또는 유료 Aggregator
- 등기부·매각물건명세서 원문 자동 대량취득 — 허가 필요

### E. 이용약관/robots/접근정책 **확인 필요 영역(무단 크롤링 금지)**
- courtauction.go.kr, 민간 경매 집계 사이트 → **자동 크롤링 전제 개발 금지**. 사람이 열람은 합법이나 프로그램 자동수집은 약관/판례 리스크.

**GAS 실행 한도(대략 · 반드시 공식 문서 확인):**
- 스크립트 1회 실행시간 제한, 트리거 총 실행시간/일, UrlFetch 호출수/일 등 한도가 있음 →
  공식: https://developers.google.com/apps-script/guides/services/quotas *(수치는 계정유형별·시점별 상이, 확인 필요)*
- 대응: **배치 처리**(한 번에 N건씩, 페이지네이션), 실패 재시도 큐, 처리 커서(마지막 처리 위치)를 Sheets에 저장.

---

## 3. 경매 데이터 자동 수집 구조

### 3-1. 합법 소스 우선순위 (확인된 사실 기준)
| 데이터 | 공식 무료 제공 | 방법 | 상태 |
|---|---|---|---|
| **국토부 실거래가(아파트 등)** | ✅ 있음(공공데이터포털) | REST(XML), 서비스키 | **본 앱 실연동 완료**(`molit.py`) |
| 공공데이터포털 각종 부동산 통계 | ✅ 있음 | REST | 보조지표로 활용 가능 |
| **법원 경매물건(개별)** | ❌ 무료 공식 API 없음 | (A)대법원 협의 (B)유료 Aggregator (C)수동 입력 | **크롤링 안 함** |

### 3-2. GAS 수집기 예시 (국토부 실거래가 → 백엔드 적재)
```javascript
// GAS: 하루 1회 트리거. 공식 API만 호출, 백엔드로 POST.
function collectMolit() {
  const KEY = PropertiesService.getScriptProperties().getProperty('MOLIT_KEY'); // 키는 스크립트 속성에
  const LAWD = '11680';            // 법정동코드 앞5자리(예: 강남구)
  const YMD  = Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyyMM');
  const url = 'https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade'
            + '?serviceKey=' + KEY + '&LAWD_CD=' + LAWD + '&DEAL_YMD=' + YMD + '&numOfRows=1000';
  const xml = UrlFetchApp.fetch(url, {muteHttpExceptions:true}).getContentText();
  const rows = parseMolitXml_(xml);          // 정제(만원→원, 날짜, 법정동)
  // 백엔드 관리자 엔드포인트로 배치 전송 (사용자 요청과 분리)
  UrlFetchApp.fetch(BACKEND + '/api/admin/transactions/bulk', {
    method:'post', contentType:'application/json',
    headers:{Authorization:'Bearer ' + getAdminToken_()},
    payload: JSON.stringify({items: rows})
  });
}
```
> 위 `/api/admin/transactions/bulk`는 **아직 없음(추가 필요)**. 실거래를 DB에 캐시 저장하려면 만든다(§8 2단계).
> 경매물건 자체는 사람이 확인 후 기존 `POST /api/admin/auctions`로 입력(이미 구현).

### 3-3. 수집 주기(예시)
- 신규 경매물건: 하루 1~2회
- 매각기일 임박(7일 이내): 더 짧게(하루 2~3회) — 최저가/기일 변경 감지
- 실거래가: 하루 1회(또는 국토부 제공주기)

---

## 4. 자동 분석 엔진 구조 (파이프라인)

```
수집 → 원본저장(raw) → 정규화 → 물건별 분석 → 시세결합(실거래) →
권리정보 추출(체크리스트) → 예상낙찰가(시나리오) → 수익성 → 위험도 → 투자점수 → 화면
```
- **이미 구현**: 정규화, 물건별 분석, 시세결합, 권리 체크리스트, 수익성/ROI, 위험도, 투자점수.
- **추가 제안**:
  - **예상 낙찰가 시나리오**(보수/기준/공격) — 지역·유찰·실거래 기반 낙찰가율 밴드.
  - **provenance(근거 추적)**: 각 분석값이 "어느 원본에서 나왔는지" 기록.
- **원칙(코드에 반영됨)**: 데이터 없으면 임의 생성 금지 → `None`/`"확인 필요"`. 권리분석은 **"자동 분석 결과 + 검토 포인트"** 로만 표기, 법률 확정판단 금지.

---

## 5. 투자점수 산정 방식 (근거 표시)

이미 100점 만점 + 항목별 breakdown 구현(`analysis/engine.py`). 표시 예:
```
투자점수 82 / 100
· 가격 경쟁력   27/30   (최저가/감정가 = 70% → (100−70)/60×30)
· 지역성        18/20   (선호지역 일치)
· 유찰          8/10    (유찰 1회, 적정)
· 수익성        21/25   (예상 ROI 14.2% → ROI/30×25)
· 위험도        8/15    (임차인 존재 −3, 특수조건 없음)
```
**추가 표시(요구사항 반영):** 시세 대비 할인율(%), 예상 수익률(%), 유찰 매력도, 권리/임차인 위험도, 매각 가능성 → 각 값의 계산식/근거를 함께.

---

## 6. DB / 데이터 모델 (기존 + 추가)

기존 테이블(그대로): `auction_cases, properties, tenants, documents, analysis,
case_change_history, watchlist, recommendation_profiles, collection_logs, users, daily_reports`

**추가 제안 테이블:**
| 테이블 | 목적 |
|---|---|
| `raw_ingests` | 수집 원본(JSON/XML 스냅샷) 보관 — provenance 시작점 |
| `market_transactions` | 국토부 실거래 캐시(법정동·면적·거래일·금액·출처·기준일) — 매번 API 안 부르게 |
| `analysis_provenance` | 분석값별 근거 매핑(field, value, source_table, source_id, formula, computed_at) |
| `bid_estimates` | 예상 낙찰가 시나리오(conservative/base/aggressive, 근거) |

**provenance 구조 예:**
```json
{ "field":"estimated_roi", "value":14.2,
  "inputs":[{"src":"market_transactions","ids":[...]},{"src":"auction_cases","id":6}],
  "formula":"예상수익 ÷ 총투자금 × 100", "computed_at":"..." }
```
근거 문서 연결: `documents`(매각물건명세서·현황조사서·감정평가서 URL) ↔ 분석은 provenance로 추적.

---

## 7. 무료 운영 비용 및 한계

### 인프라 비교 (요금/한도는 **공식 문서 확인 필요** — 시점별 변동)
| 구성 | 저장량 | 자동실행 | 콜드스타트 | 백업 | 확장성 | 비용 |
|---|---|---|---|---|---|---|
| **Render 무료(현재)** | Postgres **90일 만료**⚠️ | — | 있음(30~50s) | 수동 | 중 | $0 |
| **Supabase 무료** | Postgres(용량·정지정책 확인 필요) | Edge/cron(확인) | 낮음 | 있음(확인) | 상 | $0 |
| **Neon 무료** | Postgres(브랜치·용량 확인 필요) | — | scale-to-zero 존재 | 있음(확인) | 상 | $0 |
| **Vercel(프론트)** | 정적/SSR | Cron(확인) | **거의 없음** | — | 상 | $0 |
| **GAS + Sheets** | Sheet **셀 상한 존재**(확인 필요) | 시간트리거(한도) | — | Drive | 하~중 | $0 |
> 링크: Supabase pricing/limits, Neon pricing, Vercel limits, GAS quotas, Google Sheets 한도 — 각 공식 문서에서 **최신값 확인 필요**.

### Google Sheets를 "메인 DB"로 쓸 때의 한계
- 셀/행 상한, 동시쓰기 락, 조인·인덱스·트랜잭션 부재 → **수천~수만 행의 단순 목록/스테이징까지가 현실적**.
- 판단 기준: **행 수만 넘거나, 조인/검색/동시성 필요 → 즉시 Postgres로 이전.** (본 앱은 이미 Postgres라 Sheets는 "스테이징/로그"로만 권장)

### 무료 환경 한계 요약
- 콜드스타트(백엔드), 무료 DB 정지/만료 정책, GAS 실행 한도, 대량 문서저장 불가.

### 유료 전환 기준
- 동시 사용자/트래픽 증가로 콜드스타트가 문제 → 백엔드 유료(예: Render Starter, 확인 필요)
- 데이터/트래픽이 무료 DB 한도 근접 → 유료 DB
- 실거래 외 **경매물건 자동화가 필요** → 유료 Aggregator 계약 or 대법원 협의
- 무료 Postgres 90일/정지 정책에 걸리기 전 → Supabase/Neon로 선제 이전(비용 0 유지)

---

## 8. 개발 단계별 로드맵 (최소 침습)

### 1단계 — 무료 인프라 안정화 (코드 거의 무변경)
- DB: Supabase/Neon 무료 Postgres 생성 → `DATABASE_URL` 교체 → `alembic upgrade head`
- 프론트: Vercel 배포(Root=`frontend`) → `API_BASE`, `NEXT_PUBLIC_KAKAO_MAP_KEY` 설정
- 산출물: `render.yaml` 조정 or Vercel 설정, `docs/DEPLOY.md` 갱신
- (완료됨) 콜드스타트 안내 UI

### 2단계 — 공식 데이터 연동 (GAS)
- 신규: GAS 프로젝트(`gas/collectMolit.gs`, `gas/util.gs`) — 국토부 실거래 수집→백엔드 POST
- 신규 백엔드: `POST /api/admin/transactions/bulk`, 테이블 `market_transactions`
- 신규: `raw_ingests` 테이블(원본 스냅샷) + 저장 로직
- 파일: `app/models.py`(+2 테이블), `app/routers/admin.py`(+bulk), Alembic revision

### 3단계 — 자동 분석 강화
- `analysis_provenance` 테이블 + `analysis/engine.py`에서 provenance 기록
- 실거래 캐시(`market_transactions`) 기반으로 `services/market.py` 조회 전환(외부 API 호출 최소화)

### 4단계 — 투자점수/시나리오
- `bid_estimates` 테이블 + `analysis/engine.py`에 보수/기준/공격 낙찰가 밴드
- 프론트 상세페이지에 시나리오·근거 표시(기존 breakdown UI 확장)

### 5단계 — 사용자 기능 확장
- 인증 강화(현재 JWT 있음), 관심물건/추천/알림(웹·이메일) 다사용자화
- GAS 알림(Gmail) 또는 백엔드 Notification 서비스 연동

각 단계는 **기존 파일 수정 위주**, 기존 기능 삭제 금지.

---

## 9. Claude Code 실행용 최종 프롬프트

아래를 그대로 Claude Code에 입력하면, **먼저 저장소를 분석 → 공식 데이터 확인 → 계획 수립 → 승인 후 구현** 순서로 진행한다. (본문 §9와 동일 — 채팅에도 게시)
</content>
