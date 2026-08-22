"""수집 어댑터 인터페이스.

모든 어댑터는 동일한 RawCase(dict 유사 구조)를 산출하며, 이후 Normalizer가
공통 스키마로 정규화한다. 요청간격 제한/재시도 제한/캐싱 등은 실 어댑터가
이 계약을 지키며 자체 구현한다(원칙: 접근제한 우회 금지).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import Any

# RawCase: 소스별 원시 필드를 담은 dict. 최소한 case_number/item_number 및 source 를 포함해야 한다.
RawCase = dict[str, Any]


class BaseCollector(ABC):
    #: 이 어댑터가 산출하는 데이터의 출처 라벨
    source: str = "UNKNOWN"
    #: 검증 상태 라벨 (샘플/미검증/공식 등)
    verification_status: str = "확인 필요"

    @abstractmethod
    def fetch(self, **filters: Any) -> Iterable[RawCase]:
        """원시 경매 물건 목록을 산출. 네트워크 소스는 rate-limit/retry/cache 를 내부 준수."""
        raise NotImplementedError
