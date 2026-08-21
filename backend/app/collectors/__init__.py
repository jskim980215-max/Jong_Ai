"""수집 어댑터 레지스트리. 합법 소스 확보 시 어댑터만 교체한다."""
from __future__ import annotations

from .base import BaseCollector, RawCase
from .sample import SampleCollector
from .csv_import import CsvCollector

_REGISTRY: dict[str, type[BaseCollector]] = {
    "sample": SampleCollector,
    "csv": CsvCollector,
    # "official": OfficialApiCollector,   # 대법원 개방/승인 후 구현
    # "aggregator": AggregatorCollector,  # 라이선스 계약 후 구현
}


def get_collector(name: str, **kwargs) -> BaseCollector:
    if name not in _REGISTRY:
        raise ValueError(f"등록되지 않은 수집 어댑터: {name} (사용가능: {list(_REGISTRY)})")
    return _REGISTRY[name](**kwargs)


__all__ = ["BaseCollector", "RawCase", "get_collector", "SampleCollector", "CsvCollector"]
