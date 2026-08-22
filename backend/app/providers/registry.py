"""Provider 레지스트리 — 환경변수/이름으로 활성 Provider 선택.

AUCTION_DATA_PROVIDER=mock|court|aggregator|csv (기본 mock)
'sample' 은 하위호환을 위해 mock 으로 매핑.
"""
from __future__ import annotations

from ..config import get_settings
from .aggregator import AggregatorAuctionProvider
from .base import AuctionDataProvider
from .court import CourtAuctionProvider
from .csv_provider import CsvAuctionProvider
from .mock import MockAuctionProvider

_FACTORIES = {
    "mock": MockAuctionProvider,
    "sample": MockAuctionProvider,   # 하위호환 별칭
    "court": CourtAuctionProvider,
    "aggregator": AggregatorAuctionProvider,
    "csv": CsvAuctionProvider,
}


def get_provider(name: str | None = None, **kwargs) -> AuctionDataProvider:
    """이름(없으면 설정값)으로 Provider 인스턴스 생성."""
    resolved = (name or get_settings().effective_provider or "mock").strip().lower()
    factory = _FACTORIES.get(resolved)
    if factory is None:
        raise ValueError(
            f"알 수 없는 Provider: {resolved} (사용가능: {sorted(set(_FACTORIES))})"
        )
    return factory(**kwargs)


def available_providers() -> list[str]:
    return sorted(_FACTORIES)


# ─────────────── 실거래가(Transaction) Provider 선택 ───────────────
def get_transaction_provider():
    """MOLIT_API_KEY 가 있으면 실 Provider, 없으면 Mock(빈값) 반환.

    서비스 계층은 이 선택 결과를 사용하며, 실 Provider 오류는 잡아 graceful 처리.
    """
    from .molit import MolitTransactionProvider
    from .transactions import MockTransactionProvider

    molit = MolitTransactionProvider()
    return molit if molit.is_ready else MockTransactionProvider()


def transaction_provider_status() -> dict:
    from .molit import MolitTransactionProvider

    ready = MolitTransactionProvider().is_ready
    return {
        "provider": "MOLIT" if ready else "MOCK",
        "ready": ready,
        "state": "READY" if ready else "PENDING_EXTERNAL_APPROVAL",
        "note": None if ready else "MOLIT_API_KEY 미설정 — 국토부 실거래가 미연동(Mock 빈값)",
    }
