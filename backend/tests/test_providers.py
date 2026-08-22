"""Provider 계층 단위 테스트: 인터페이스/정규화/에러/스켈레톤."""
from __future__ import annotations

import pytest

from app.providers import (
    AuctionSearchParams,
    NormalizedAuction,
    ProviderConfigError,
    ProviderNotImplementedError,
    available_providers,
    get_provider,
)
from app.providers.aggregator import AggregatorAuctionProvider
from app.providers.court import CourtAuctionProvider
from app.providers.mock import MockAuctionProvider


def test_registry_selects_mock_by_default():
    assert isinstance(get_provider(), MockAuctionProvider)
    assert isinstance(get_provider("mock"), MockAuctionProvider)
    assert isinstance(get_provider("sample"), MockAuctionProvider)  # 하위호환 별칭
    assert "court" in available_providers()


def test_registry_unknown_raises():
    with pytest.raises(ValueError):
        get_provider("nope")


def test_mock_search_returns_normalized():
    items = MockAuctionProvider().search_auctions(AuctionSearchParams())
    assert len(items) == 5
    assert all(isinstance(a, NormalizedAuction) for a in items)
    # 출처/검증 라벨 강제
    assert all(a.source == "MOCK" for a in items)
    assert all(a.verification_status == "샘플-데모" for a in items)
    # 표준 식별자
    court, case_no, item_no = items[0].identity()
    assert case_no.startswith("2026타경")


def test_mock_search_filter():
    p = AuctionSearchParams(sido="대구광역시", property_types=["아파트"])
    items = MockAuctionProvider().search_auctions(p)
    assert len(items) >= 1
    assert all(a.sido == "대구광역시" and a.property_type == "아파트" for a in items)


def test_mock_get_auction_and_documents():
    prov = MockAuctionProvider()
    a = prov.get_auction("대구지방법원|2026타경10001|1")
    assert a is not None and a.case_number == "2026타경10001"
    docs = prov.get_auction_documents("대구지방법원|2026타경10001|1")
    assert any(d.document_type == "매각물건명세서" for d in docs)
    # 없는 물건
    assert prov.get_auction("없음|9999타경0000|1") is None


def test_missing_field_not_invented():
    """공식데이터에 없는 필드는 임의 생성하지 않고 None 유지."""
    items = MockAuctionProvider().search_auctions(AuctionSearchParams())
    # 좌표/배당요구종기/입찰보증금이 없는 샘플 물건을 골라 검증
    a = next(x for x in items if x.case_number == "2026타경10002")
    assert a.latitude is None and a.longitude is None
    assert a.distribution_demand_deadline is None
    assert a.bid_deposit is None


def test_court_official_pending_approval():
    """official 모드는 공식 접근 확정 전이라 PENDING 예외."""
    prov = CourtAuctionProvider(mode="official")
    assert prov.name == "COURT_OFFICIAL"
    with pytest.raises(ProviderNotImplementedError):
        prov.search_auctions(AuctionSearchParams())
    with pytest.raises(ProviderNotImplementedError):
        prov.get_auction("x")


def test_court_mock_returns_sample():
    """mock 모드는 샘플 데이터를 표준 DTO로 반환(source=COURT_MOCK)."""
    prov = CourtAuctionProvider(mode="mock")
    items = prov.search_auctions(AuctionSearchParams())
    assert len(items) == 5
    assert all(a.source == "COURT_MOCK" for a in items)


def test_aggregator_requires_config():
    """API 키/BASE_URL 미설정이면 ProviderConfigError (가짜 호출 안 함)."""
    prov = AggregatorAuctionProvider(base_url="", api_key="")
    with pytest.raises(ProviderConfigError):
        prov.search_auctions(AuctionSearchParams())


def test_aggregator_configured_but_unimplemented():
    """설정돼 있어도 엔드포인트 미확정이므로 NotImplemented (가짜 데이터 금지)."""
    prov = AggregatorAuctionProvider(base_url="https://example.invalid", api_key="k")
    with pytest.raises(ProviderNotImplementedError):
        prov.search_auctions(AuctionSearchParams())
