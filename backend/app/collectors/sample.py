"""데모/샘플 수집 어댑터.

실제 사건이 아닌 가상 데이터이며, 모든 레코드에 source=SAMPLE 라벨을 강제한다.
개인정보(임차인명)는 마스킹된 형태로만 포함한다. 실 서비스에서는 이 어댑터를
합법적으로 확보한 소스 어댑터로 교체한다.
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .base import BaseCollector, RawCase

_DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "sample_auctions.json"


class SampleCollector(BaseCollector):
    source = "SAMPLE"
    verification_status = "샘플-데모"

    def __init__(self, data_file: str | Path | None = None):
        self.data_file = Path(data_file) if data_file else _DATA_FILE

    def fetch(self, **filters: Any) -> Iterable[RawCase]:
        raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        for row in raw:
            row["source"] = self.source
            row["verification_status"] = self.verification_status
            row["source_url"] = row.get("source_url", "sample://demo")
            yield row
