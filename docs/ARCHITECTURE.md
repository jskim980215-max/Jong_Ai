# STEP 5. 시스템 아키텍처

```
[Court Auction Data Source]        ← 공식 협의 API / 라이선스 Aggregator / CSV / SAMPLE(현재)
          │
          ▼
[Collector 어댑터]  BaseCollector 인터페이스 (rate-limit·retry·cache는 실 어댑터가 준수)
          │  RawCase(dict)
          ▼
[Normalizer]  날짜/금액/주소 정규화, 추정 금지(불명확 → None)
          │
          ▼
[Ingest]  dedup(유니크키) + 변경감지(case_change_history) + CollectionLog
          │
          ▼
[PostgreSQL]  auction_cases / properties / tenants / documents / analysis ...
          │
          ▼
[Analysis Engine]  할인율·투자점수(근거)·수익성/ROI(계산식)·위험도·권리체크리스트
          │
          ▼
[Recommendation Engine]  사용자 프로필 필터 + 재점수화
          │
          ▼
[Web / REST API (FastAPI)]  검색·상세·수익성·추천·관심물건·관리자
          │
          ▼
[Notification Service]  Web/Email(현재) → Kakao/Telegram/Discord/Push(확장 인터페이스)
```

## 기술 스택 (MVP 채택)
- **Backend**: FastAPI + SQLAlchemy 2.0 (Python 3.11)
- **DB**: PostgreSQL (로컬/테스트는 SQLite 자동 폴백)
- **Frontend**: Next.js(App Router) + TypeScript + Tailwind (최소 화면)
- **Cache/Worker**: Redis + Celery/BullMQ (Phase 10~11, 현재는 엔드포인트/CLI 트리거)
- **Deploy**: Docker Compose → AWS (Phase 11)

## 계층 분리 원칙
- 수집(Collector)은 완전히 교체 가능. 합법 소스 확보 시 어댑터만 추가/교체.
- 분석은 순수 함수 중심(입력→근거 포함 출력)으로 테스트 용이.
- 알림은 채널 인터페이스로 분리되어 확장 시 코드 변경 최소화.

## 보안 (STEP 21)
- JWT 인증(bcrypt 해시), 관리자 권한 분리(require_admin)
- 입력값 검증(Pydantic), ORM 파라미터 바인딩(SQL Injection 방지)
- 개인정보 최소수집: 임차인명은 마스킹 저장(`김**`), verification_status 라벨링
- (운영 추가 예정) API Rate limit, CSRF, CORS 도메인 제한, 감사 로그
