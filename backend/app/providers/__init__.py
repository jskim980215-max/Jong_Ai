"""데이터 Provider(어댑터) 계층.

애플리케이션은 이 계층의 표준 DTO/인터페이스만 사용한다.
데이터 제공 방식이 바뀌어도 Provider 구현체만 교체하면 된다.
"""
from __future__ import annotations

from .base import (
    AuctionDataProvider,
    AuctionSearchParams,
    NormalizedAuction,
    NormalizedDocument,
    NormalizedProperty,
    NormalizedTenant,
)
from .errors import (
    InvalidAuctionDataError,
    ProviderAuthenticationError,
    ProviderConfigError,
    ProviderError,
    ProviderNotImplementedError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from .registry import available_providers, get_provider

__all__ = [
    "AuctionDataProvider",
    "AuctionSearchParams",
    "NormalizedAuction",
    "NormalizedDocument",
    "NormalizedProperty",
    "NormalizedTenant",
    "get_provider",
    "available_providers",
    "ProviderError",
    "ProviderTimeoutError",
    "ProviderAuthenticationError",
    "ProviderRateLimitError",
    "InvalidAuctionDataError",
    "ProviderNotImplementedError",
    "ProviderConfigError",
]
