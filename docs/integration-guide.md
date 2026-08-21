# 실 Provider 연결 가이드

실제 경매 데이터를 붙일 때의 절차. 앱 코드는 고치지 않고 **Provider만 구현/교체**한다.

## 0. 사전 확인 (필수)
- 대상 소스의 **이용약관·자동화 허용·상업적 이용·개인정보 제한·robots 정책** 확인.
- 공식 문서로 확인 안 된 접근 방식은 구현하지 않는다.

## 1. Aggregator(라이선스 API) 연결
1. 업체 계약 후 키 확보.
2. `.env` (커밋 금지):
   ```
   AUCTION_DATA_PROVIDER=aggregator
   AGGREGATOR_BASE_URL=https://<vendor>/api
   AGGREGATOR_API_KEY=<secret>
   ```
3. `app/providers/aggregator.py`:
   - `search_auctions/get_auction/get_auction_documents` 의 `ProviderNotImplementedError` 를
     실제 호출로 대체(`self._get(...)` 골격 활용).
   - `_to_normalized(external) -> NormalizedAuction` 구현(필드 매핑).
4. 오류 매핑 확인: 타임아웃→`ProviderTimeoutError`, 401/403→`Auth`, 429→`RateLimit`.
5. 테스트 추가 후 `POST /api/admin/collect?provider=aggregator` 로 검증.

## 2. 법원 공식 데이터 연결
1. `publicapi@scourt.go.kr` 로 제공 방식/약관 확정([DATA ACCESS/LEGAL REVIEW]).
2. `.env`: `AUCTION_DATA_PROVIDER=court`, 필요한 `COURT_PROVIDER_BASE_URL` 등.
3. `app/providers/court.py` 의 메서드를 확정 방식대로 구현 + `_to_normalized`.
4. **크롤링 우회/약관 위반 금지.** 승인된 접근수단만 사용.

## 3. 지도/실거래가 연결 (확장)
- `app/providers/transactions.py` 의 `MolitTransactionProvider`/`KakaoGeocodingProvider` 등을 구현.
- 키는 backend 환경변수로만. 프론트에서 외부 API 직접 호출 금지(SSRF/키노출 방지).
- 흐름: `Auction → geocode(address) → (lat,lng) 저장 → get_transactions(주변) → 시세분석`.

## 4. 보안 체크리스트
- API 키는 `.env`(gitignore) → backend 만. 로그에 키 출력 금지.
- 외부 호출은 backend에서. 사용자 입력/외부 URL 검증(SSRF 검토).
- Rate limit/timeout/retry 정책 적용(`PROVIDER_TIMEOUT_SECONDS` 등).
- 사용자에겐 `ProviderError.user_message` 만 노출, 내부 상세/stack trace 금지.

## 5. 운영 전환 체크
- [ ] 대상 소스 약관/허용범위 문서화 및 근거 보관
- [ ] Provider 구현 + 정규화 매핑 + 단위/실패 테스트
- [ ] `.env` 설정(키 커밋 안 됨) 및 `GET /api/admin/providers` 확인
- [ ] `POST /api/admin/collect` 성공 + `collection_logs` 정상
- [ ] dedup(법원+사건번호+물건번호) 및 변경이력 동작 확인
- [ ] 기존 Mock 테스트 포함 전체 그린
