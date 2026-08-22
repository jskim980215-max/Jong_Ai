# 데이터 Provider

## 인터페이스 (`app/providers/base.py`)

```python
class AuctionDataProvider(ABC):
    name: str                      # 출처 라벨 (DB source 컬럼)
    verification_status: str       # 신뢰 라벨

    def search_auctions(self, params: AuctionSearchParams) -> list[NormalizedAuction]: ...
    def get_auction(self, identity: str) -> NormalizedAuction | None: ...
    def get_auction_documents(self, identity: str) -> list[NormalizedDocument]: ...
```

- `identity` 형식: `"법원|사건번호|물건번호"` (또는 `"사건번호|물건번호"`).
- 모든 구현체는 자기 응답을 **표준 DTO(`NormalizedAuction`)** 로 정규화해 반환한다.

## 구현 현황

| Provider | 상태 | source | 설명 |
|---|---|---|---|
| `MockAuctionProvider` | ✅ 구현 | `MOCK` | 샘플 JSON + normalizer 재사용. 데모 라벨 강제. |
| `CsvAuctionProvider` | ✅ 구현 | `CSV_IMPORT` | 운영자가 확보한 CSV 적재. |
| `CourtAuctionProvider` | ⛔ 골격 | `COURT` | 공식 접근수단 확정 전. 모든 메서드 `ProviderNotImplementedError`. 크롤링 미구현. |
| `AggregatorAuctionProvider` | ⛔ 골격 | `AGGREGATOR` | HTTP/에러매핑 골격만. 엔드포인트 미확정 → `ProviderNotImplementedError`, 키 미설정 → `ProviderConfigError`. |

> Court/Aggregator 는 **가짜 데이터를 반환하지 않는다.** 확정 전에는 명시적 예외를 던진다.

## 타입 에러 (`app/providers/errors.py`)

| 예외 | code | 트리거 |
|---|---|---|
| `ProviderTimeoutError` | `PROVIDER_TIMEOUT` | 외부 응답 지연/HTTP 오류 |
| `ProviderAuthenticationError` | `PROVIDER_AUTH` | 401/403 |
| `ProviderRateLimitError` | `PROVIDER_RATE_LIMIT` | 429 |
| `InvalidAuctionDataError` | `INVALID_AUCTION_DATA` | 필수필드/가격/날짜 규칙 위반 |
| `ProviderNotImplementedError` | `PROVIDER_NOT_IMPLEMENTED` | 미구현 Provider 호출 |
| `ProviderConfigError` | `PROVIDER_CONFIG` | BASE_URL/API_KEY 등 설정 누락 |

각 예외는 `user_message`(안전 메시지)를 가지며, 라우터는 내부 상세/stack trace를 노출하지 않는다.

## 새 Provider 추가 방법
1. `AuctionDataProvider` 를 구현하고 응답을 `NormalizedAuction` 으로 매핑.
2. `app/providers/registry.py::_FACTORIES` 에 이름 등록.
3. 필요한 설정을 `app/config.py` + `.env.example` 에 추가(키는 backend 전용).
4. 단위 테스트(정규화/에러/실패) 추가.

## 지도/실거래가 확장 인터페이스 (`app/providers/transactions.py`)
- `TransactionDataProvider.get_transactions(params) -> list[Transaction]`
- `GeocodingProvider.geocode(address) -> GeoPoint | None`
- 현재 `Mock*` 은 임의 데이터를 만들지 않고 빈 값/None 반환. 실 연동은 골격 TODO.
