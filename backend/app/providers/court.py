"""법원 경매 Provider — official/mock 이중 구조.

CourtAuctionProvider (파사드)
  ├── CourtOfficialProvider  : 공식 접근수단 확정 전 → PENDING_EXTERNAL_APPROVAL
  └── MockCourtAuctionProvider : 개발/데모용(샘플 재사용, source=COURT_MOCK)

선택: 환경변수 COURT_AUCTION_PROVIDER=official|mock (기본 mock).

⚠ 원칙: 대법원 공식 API 사용 여부/엔드포인트/인증방식이 확인되지 않았으므로
   임의 endpoint 를 만들어 실제 API 라고 주장하지 않는다. 확인 전에는 official 이
   명시적 예외를 던진다(가짜 데이터 없음, 크롤링 없음).

공식 연동 시 확인 필요(코드로 추측 금지):
  [DATA ACCESS REQUIRED]  publicapi@scourt.go.kr 제공 여부/방식
  [LEGAL/TERMS REVIEW REQUIRED]  이용약관·자동화·상업적 이용·개인정보·호출제한
  [IMPLEMENTATION REQUIRED]  확정 방식에 맞춘 파서/정규화
"""
from __future__ import annotations

from ..config import get_settings
from .base import (
    AuctionDataProvider,
    AuctionSearchParams,
    NormalizedAuction,
    NormalizedDocument,
)
from .errors import ProviderNotImplementedError
from .mock import MockAuctionProvider

_PENDING = (
    "법원 공식 경매 데이터 접근수단이 확인되지 않았습니다(PENDING_EXTERNAL_APPROVAL). "
    "[DATA ACCESS REQUIRED] / [LEGAL/TERMS REVIEW REQUIRED] / [IMPLEMENTATION REQUIRED]"
)


class CourtOfficialProvider(AuctionDataProvider):
    """공식 법원 데이터 — 접근 확정 전. 모든 메서드 PENDING 예외."""

    name = "COURT_OFFICIAL"
    verification_status = "공식-법원(승인대기)"
    state = "PENDING_EXTERNAL_APPROVAL"

    def __init__(self, base_url: str | None = None):
        self.base_url = base_url or get_settings().court_provider_base_url

    def search_auctions(self, params: AuctionSearchParams) -> list[NormalizedAuction]:
        raise ProviderNotImplementedError(_PENDING, provider=self.name)

    def get_auction(self, identity: str) -> NormalizedAuction | None:
        raise ProviderNotImplementedError(_PENDING, provider=self.name)

    def get_auction_documents(self, identity: str) -> list[NormalizedDocument]:
        raise ProviderNotImplementedError(_PENDING, provider=self.name)


class MockCourtAuctionProvider(MockAuctionProvider):
    """개발/데모용 법원 경매 Provider. 샘플 재사용, 출처 라벨만 구분."""

    name = "COURT_MOCK"
    verification_status = "샘플-데모(법원)"


class CourtAuctionProvider(AuctionDataProvider):
    """파사드: 설정(COURT_AUCTION_PROVIDER)에 따라 official/mock 위임."""

    name = "COURT"

    def __init__(self, mode: str | None = None, **kwargs):
        resolved = (mode or get_settings().court_auction_provider or "mock").strip().lower()
        if resolved == "official":
            self._impl: AuctionDataProvider = CourtOfficialProvider(**kwargs)
        else:
            self._impl = MockCourtAuctionProvider(**kwargs)
        self.mode = resolved
        self.name = self._impl.name
        self.verification_status = self._impl.verification_status

    def search_auctions(self, params: AuctionSearchParams) -> list[NormalizedAuction]:
        return self._impl.search_auctions(params)

    def get_auction(self, identity: str) -> NormalizedAuction | None:
        return self._impl.get_auction(identity)

    def get_auction_documents(self, identity: str) -> list[NormalizedDocument]:
        return self._impl.get_auction_documents(identity)
