"""MockAuctionProvider — 개발/데모용 표준 Provider.

기존 샘플 데이터(data/sample_auctions.json)와 normalizer 를 **재사용**한다.
모든 레코드에 source='MOCK', verification_status='샘플-데모' 라벨을 강제하여
실제 데이터로 오인되지 않게 한다. 데이터를 임의 생성하지 않는다.
"""
from __future__ import annotations

from datetime import datetime

from ..collectors.sample import SampleCollector
from ..normalizer import normalize
from .base import (
    AuctionDataProvider,
    AuctionSearchParams,
    NormalizedAuction,
    NormalizedDocument,
)
from .errors import InvalidAuctionDataError


class MockAuctionProvider(AuctionDataProvider):
    name = "MOCK"
    verification_status = "샘플-데모"

    def __init__(self, data_file: str | None = None):
        self._collector = SampleCollector(data_file=data_file)

    # ── 내부: 원시 → 표준 DTO ──
    def _load(self) -> list[NormalizedAuction]:
        out: list[NormalizedAuction] = []
        for raw in self._collector.fetch():
            norm = normalize(raw)
            c = norm["case"]
            if not c.get("case_number"):
                raise InvalidAuctionDataError("case_number 누락", provider=self.name)
            out.append(NormalizedAuction(
                **_case_fields(c),
                property_=norm["property"],
                tenants=norm["tenants"],
                documents=norm["documents"],
                source=self.name,
                verification_status=self.verification_status,
                collected_at=datetime.utcnow(),
                data_version="mock-1",
            ))
        return out

    # ── 인터페이스 ──
    def search_auctions(self, params: AuctionSearchParams) -> list[NormalizedAuction]:
        items = self._load()
        items = [a for a in items if _matches(a, params)]
        return items[params.offset: params.offset + params.limit]

    def get_auction(self, identity: str) -> NormalizedAuction | None:
        court, case_number, item_number = _parse_identity(identity)
        for a in self._load():
            if a.case_number == case_number and a.item_number == item_number and (
                court is None or a.court_name == court
            ):
                return a
        return None

    def get_auction_documents(self, identity: str) -> list[NormalizedDocument]:
        a = self.get_auction(identity)
        return a.documents if a else []


# 명시적으로 따로 설정하는 출처/메타 키는 spread 에서 제외 (중복 kwarg 방지)
_META_KEYS = {"source", "source_url", "verification_status", "collected_at", "data_version"}


def _case_fields(case: dict) -> dict:
    return {
        k: v for k, v in case.items()
        if k in NormalizedAuction.model_fields and k not in _META_KEYS
    }


def _parse_identity(identity: str) -> tuple[str | None, str, str]:
    """'법원|사건번호|물건번호' 또는 '사건번호' 형식 허용."""
    parts = identity.split("|")
    if len(parts) == 3:
        return (parts[0] or None), parts[1], parts[2]
    if len(parts) == 2:
        return None, parts[0], parts[1]
    return None, identity, "1"


def _matches(a: NormalizedAuction, p: AuctionSearchParams) -> bool:
    if p.sido and a.sido != p.sido:
        return False
    if p.sigungu and a.sigungu != p.sigungu:
        return False
    if p.eupmyeondong and a.eupmyeondong != p.eupmyeondong:
        return False
    if p.court_name and a.court_name != p.court_name:
        return False
    if p.property_types and a.property_type not in p.property_types:
        return False
    if p.keyword and p.keyword not in (a.address or ""):
        return False
    if p.appraisal_min is not None and (a.appraisal_price or 0) < p.appraisal_min:
        return False
    if p.appraisal_max is not None and (a.appraisal_price or 0) > p.appraisal_max:
        return False
    if p.min_bid_min is not None and (a.minimum_bid_price or 0) < p.min_bid_min:
        return False
    if p.min_bid_max is not None and (a.minimum_bid_price or 0) > p.min_bid_max:
        return False
    if p.min_failed_bids is not None and a.failed_bid_count < p.min_failed_bids:
        return False
    if p.bid_date_from and (a.bid_date is None or a.bid_date < p.bid_date_from):
        return False
    if p.bid_date_to and (a.bid_date is None or a.bid_date > p.bid_date_to):
        return False
    return True
