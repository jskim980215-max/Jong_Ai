"""AggregatorAuctionProvider — 라이선스 상용 Aggregator API 연동 Provider (골격).

⚠ 현재 상태: HTTP 클라이언트/에러매핑/정규화 자리까지는 갖췄으나, 구체 엔드포인트·
스키마는 계약된 업체가 정해져야 확정된다. 확정 전에는 임의 엔드포인트를 호출하지 않는다.

TODO 마커:
  [LEGAL/TERMS REVIEW REQUIRED]  업체 이용약관·재판매/캐싱 허용범위 확인
  [API KEY REQUIRED]  AGGREGATOR_API_KEY / AGGREGATOR_BASE_URL (.env, 프론트 노출 금지)
  [IMPLEMENTATION REQUIRED]  실제 엔드포인트/응답스키마 → _to_normalized 매핑 구현

설계 포인트:
  · API Key는 backend 환경변수로만 주입, 로그에 출력 금지.
  · timeout/retry/rate-limit 정책 공통 적용.
  · 외부 응답을 그대로 신뢰하지 않고 표준 DTO로 정규화·검증.
"""
from __future__ import annotations

from ..config import get_settings
from .base import (
    AuctionDataProvider,
    AuctionSearchParams,
    NormalizedAuction,
    NormalizedDocument,
)
from .errors import (
    ProviderAuthenticationError,
    ProviderConfigError,
    ProviderNotImplementedError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)

settings = get_settings()


class AggregatorAuctionProvider(AuctionDataProvider):
    name = "AGGREGATOR"
    verification_status = "제3자-집계(연결전)"

    def __init__(self, base_url: str | None = None, api_key: str | None = None):
        self.base_url = base_url or settings.aggregator_base_url
        # [API KEY REQUIRED] 키는 환경변수로만. 절대 로그/응답에 노출하지 않는다.
        self._api_key = api_key or settings.aggregator_api_key

    def _require_config(self) -> None:
        if not self.base_url or not self._api_key:
            raise ProviderConfigError(
                "AGGREGATOR_BASE_URL / AGGREGATOR_API_KEY 미설정 [API KEY REQUIRED]",
                provider=self.name,
            )

    def search_auctions(self, params: AuctionSearchParams) -> list[NormalizedAuction]:
        self._require_config()
        # [IMPLEMENTATION REQUIRED] 계약 업체 확정 후 실제 호출/매핑 구현.
        # 예시 골격(엔드포인트 확정 전 실행 금지):
        #   data = self._get("/v1/auctions", params=self._to_query(params))
        #   return [self._to_normalized(x) for x in data["items"]]
        raise ProviderNotImplementedError(
            "Aggregator 엔드포인트/스키마 미확정 [IMPLEMENTATION REQUIRED]", provider=self.name
        )

    def get_auction(self, identity: str) -> NormalizedAuction | None:
        self._require_config()
        raise ProviderNotImplementedError(
            "Aggregator 단건 조회 미구현 [IMPLEMENTATION REQUIRED]", provider=self.name
        )

    def get_auction_documents(self, identity: str) -> list[NormalizedDocument]:
        self._require_config()
        raise ProviderNotImplementedError(
            "Aggregator 문서 조회 미구현 [IMPLEMENTATION REQUIRED]", provider=self.name
        )

    # ── HTTP 계층 골격 (엔드포인트 확정 후 사용) ──
    def _get(self, path: str, params: dict | None = None) -> dict:
        """공통 GET. 외부 오류를 표준 ProviderError로 매핑 (사용자에 내부상세 미노출).

        [IMPLEMENTATION REQUIRED] 실제 사용 시 아래 httpx 호출을 활성화.
        """
        import httpx  # 지연 import (미구현 상태에서 강제 의존 방지)

        headers = {"Authorization": f"Bearer {self._api_key}"}  # 로그 출력 금지
        url = self.base_url.rstrip("/") + path
        try:
            resp = httpx.get(
                url, params=params, headers=headers,
                timeout=settings.provider_timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(provider=self.name) from exc
        except httpx.HTTPError as exc:
            raise ProviderTimeoutError(str(exc), provider=self.name) from exc

        if resp.status_code in (401, 403):
            raise ProviderAuthenticationError(provider=self.name)
        if resp.status_code == 429:
            raise ProviderRateLimitError(provider=self.name)
        resp.raise_for_status()
        return resp.json()

    # [IMPLEMENTATION REQUIRED] 외부 응답 → 표준 DTO 매핑 자리
    # def _to_normalized(self, external: dict) -> NormalizedAuction: ...
