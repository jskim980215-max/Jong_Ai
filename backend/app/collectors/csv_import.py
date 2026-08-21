"""CSV/수기 업로드 어댑터.

운영자가 합법적으로 확보한 데이터(예: 승인된 다운로드, 수기 입력)를 CSV로 적재.
컬럼명은 정규화 스키마 키와 동일하게 맞춘다(누락 컬럼은 빈 값 처리).
"""
from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .base import BaseCollector, RawCase

_INT_FIELDS = {"appraisal_price", "minimum_bid_price", "failed_bid_count"}


class CsvCollector(BaseCollector):
    source = "CSV_IMPORT"
    verification_status = "운영자 입력"

    def __init__(self, csv_path: str | Path, source_label: str | None = None):
        self.csv_path = Path(csv_path)
        if source_label:
            self.source = source_label

    def fetch(self, **filters: Any) -> Iterable[RawCase]:
        with self.csv_path.open(encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                clean: RawCase = {"source": self.source, "verification_status": self.verification_status}
                for key, val in row.items():
                    if val == "" or val is None:
                        continue
                    clean[key] = int(val) if key in _INT_FIELDS else val
                yield clean
