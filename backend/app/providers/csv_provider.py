"""CsvAuctionProvider — 운영자가 합법적으로 확보한 CSV 데이터를 표준 DTO로 공급.

기존 CsvCollector + normalizer 를 재사용한다. search 필터는 인메모리 적용.
"""
from __future__ import annotations

from datetime import datetime

from ..collectors.csv_import import CsvCollector
from ..normalizer import normalize
from .base import (
    AuctionDataProvider,
    AuctionSearchParams,
    NormalizedAuction,
    NormalizedDocument,
)
from .errors import InvalidAuctionDataError
from .mock import _case_fields, _matches, _parse_identity


class CsvAuctionProvider(AuctionDataProvider):
    name = "CSV_IMPORT"
    verification_status = "운영자 입력"

    def __init__(self, csv_path: str, source_label: str | None = None):
        self._collector = CsvCollector(csv_path, source_label=source_label)
        if source_label:
            self.name = source_label

    def _load(self) -> list[NormalizedAuction]:
        out: list[NormalizedAuction] = []
        for raw in self._collector.fetch():
            c = normalize(raw)["case"]
            if not c.get("case_number"):
                raise InvalidAuctionDataError("case_number 누락", provider=self.name)
            norm = normalize(raw)
            out.append(NormalizedAuction(
                **_case_fields(norm["case"]),
                property_=norm["property"],
                tenants=norm["tenants"],
                documents=norm["documents"],
                source=self.name,
                verification_status=self.verification_status,
                collected_at=datetime.utcnow(),
            ))
        return out

    def search_auctions(self, params: AuctionSearchParams) -> list[NormalizedAuction]:
        items = [a for a in self._load() if _matches(a, params)]
        return items[params.offset: params.offset + params.limit]

    def get_auction(self, identity: str) -> NormalizedAuction | None:
        _, case_number, item_number = _parse_identity(identity)
        return next(
            (a for a in self._load() if a.case_number == case_number and a.item_number == item_number),
            None,
        )

    def get_auction_documents(self, identity: str) -> list[NormalizedDocument]:
        a = self.get_auction(identity)
        return a.documents if a else []
