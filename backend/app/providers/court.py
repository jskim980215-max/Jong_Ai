"""CourtAuctionProvider — 대한민국 법원 경매정보 직접 연동 Provider (골격).

⚠ 현재 상태: interface/skeleton 만 존재. 실제 데이터 접근은 구현하지 않는다.

이유(docs/external-data-sources.md · docs/DATA_SOURCE_RESEARCH.md 참조):
  · courtauction.go.kr 는 개별 경매물건을 제공하는 공개 오픈 API가 확인되지 않음.
  · 사이트는 WebSquare 기반이며 자동접근에 방어적(robots 503).
  · 국내 판례상 robots/이용약관 미준수 수집은 법적 리스크.

따라서:
  · 크롤링을 임의로 구현하지 않는다(원칙).
  · 공식 데이터 접근수단이 확정되면(사법정보공유포털 개방/데이터 제공 협의) 이 클래스만 구현한다.

TODO 마커:
  [DATA ACCESS REQUIRED]  publicapi@scourt.go.kr 정식 문의로 경매물건 제공 여부·방식 확정
  [LEGAL/TERMS REVIEW REQUIRED]  이용약관·자동화 허용범위·상업적 이용 가능 여부 확인
  [IMPLEMENTATION REQUIRED]  확정된 방식(API/승인 다운로드)에 맞춘 파서·정규화 구현
"""
from __future__ import annotations

from .base import (
    AuctionDataProvider,
    AuctionSearchParams,
    NormalizedAuction,
    NormalizedDocument,
)
from .errors import ProviderNotImplementedError

_NOT_READY = (
    "CourtAuctionProvider 는 공식 데이터 접근수단이 확정되지 않아 아직 연결되지 않았습니다. "
    "[DATA ACCESS REQUIRED] / [LEGAL/TERMS REVIEW REQUIRED] / [IMPLEMENTATION REQUIRED]"
)


class CourtAuctionProvider(AuctionDataProvider):
    name = "COURT"
    verification_status = "공식-법원(연결전)"

    def __init__(self, base_url: str | None = None):
        # 확정 시 base_url·인증정보를 backend 환경변수로만 주입 (프론트 노출 금지)
        self.base_url = base_url

    def search_auctions(self, params: AuctionSearchParams) -> list[NormalizedAuction]:
        # [IMPLEMENTATION REQUIRED] 공식 접근수단 확정 후 구현.
        raise ProviderNotImplementedError(_NOT_READY, provider=self.name)

    def get_auction(self, identity: str) -> NormalizedAuction | None:
        raise ProviderNotImplementedError(_NOT_READY, provider=self.name)

    def get_auction_documents(self, identity: str) -> list[NormalizedDocument]:
        raise ProviderNotImplementedError(_NOT_READY, provider=self.name)

    # [IMPLEMENTATION REQUIRED] 공식 응답 → 표준 DTO 매핑 자리
    # def _to_normalized(self, external: dict) -> NormalizedAuction: ...
