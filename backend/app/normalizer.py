"""RawCase → 정규화된 dict 구조로 변환.

- 날짜 문자열을 date 로 파싱
- 주소에서 시/도·시/군/구 보정(제공 안된 경우 주소 앞부분에서 추출)
- 정수 필드 정리
정규화 실패 필드는 None 으로 두고(추정하지 않음), 이후 UI에서 "확인 필요"로 표기.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

_SIDO_TOKENS = (
    "서울특별시", "부산광역시", "대구광역시", "인천광역시", "광주광역시", "대전광역시",
    "울산광역시", "세종특별자치시", "경기도", "강원특별자치도", "강원도", "충청북도",
    "충청남도", "전라북도", "전북특별자치도", "전라남도", "경상북도", "경상남도",
    "제주특별자치도",
)


def _parse_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    for fmt in ("%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(str(value).strip(), fmt).date()
        except ValueError:
            continue
    return None


def _parse_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value).strip()[:19], fmt)
        except ValueError:
            continue
    return None


def _parse_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    digits = str(value).replace(",", "").replace("원", "").strip()
    try:
        return int(float(digits))
    except ValueError:
        return None


def _split_address(address: str | None) -> tuple[str | None, str | None]:
    if not address:
        return None, None
    parts = address.split()
    sido = next((t for t in parts if t in _SIDO_TOKENS), None)
    sigungu = None
    if sido:
        idx = parts.index(sido)
        if idx + 1 < len(parts):
            sigungu = parts[idx + 1]
    return sido, sigungu


def normalize(raw: dict[str, Any]) -> dict[str, Any]:
    address = raw.get("address")
    sido = raw.get("sido")
    sigungu = raw.get("sigungu")
    if not sido or not sigungu:
        d_sido, d_sigungu = _split_address(address)
        sido = sido or d_sido
        sigungu = sigungu or d_sigungu

    case = {
        "source": raw.get("source", "UNKNOWN"),
        "source_url": raw.get("source_url"),
        "verification_status": raw.get("verification_status", "확인 필요"),
        "case_number": str(raw["case_number"]).strip(),
        "court_name": raw.get("court_name"),
        "department": raw.get("department"),
        "item_number": str(raw.get("item_number", "1")).strip(),
        "court_code": raw.get("court_code"),
        "case_name": raw.get("case_name"),
        "property_type": raw.get("property_type"),
        "property_name": raw.get("property_name"),
        "legal_dong_code": raw.get("legal_dong_code"),
        "address": address,
        "sido": sido,
        "sigungu": sigungu,
        "eupmyeondong": raw.get("eupmyeondong"),
        "road_address": raw.get("road_address"),
        "jibun": raw.get("jibun"),
        "latitude": _to_float(raw.get("latitude")),
        "longitude": _to_float(raw.get("longitude")),
        "appraisal_price": _parse_int(raw.get("appraisal_price")),
        "minimum_bid_price": _parse_int(raw.get("minimum_bid_price")),
        "bid_deposit": _parse_int(raw.get("bid_deposit")),
        "expected_sale_price": _parse_int(raw.get("expected_sale_price")),
        "bid_date": _parse_date(raw.get("bid_date")),
        "first_bid_date": _parse_date(raw.get("first_bid_date")),
        "sale_decision_date": _parse_date(raw.get("sale_decision_date")),
        "bid_time": raw.get("bid_time"),
        "bid_location": raw.get("bid_location"),
        "distribution_demand_deadline": _parse_date(raw.get("distribution_demand_deadline")),
        "failed_bid_count": _parse_int(raw.get("failed_bid_count")) or 0,
        "status": raw.get("status"),
        "sale_status": raw.get("sale_status"),
        "special_conditions": raw.get("special_conditions") or [],
        "data_version": raw.get("data_version"),
        "collected_at": _parse_datetime(raw.get("collected_at")),
    }

    prop = raw.get("property") or {}
    property_ = {
        "land_area": _to_float(prop.get("land_area")),
        "building_area": _to_float(prop.get("building_area")),
        "exclusive_area": _to_float(prop.get("exclusive_area")),
        "floor": _to_str(prop.get("floor")),
        "total_floor": _to_str(prop.get("total_floor")),
        "structure": prop.get("structure"),
        "approval_date": _parse_date(prop.get("approval_date")),
        "parking": prop.get("parking"),
        "usage": prop.get("usage"),
        "direction": prop.get("direction"),
    } if prop else None

    tenants = []
    for t in raw.get("tenants", []) or []:
        tenants.append({
            "tenant_name": t.get("tenant_name"),
            "deposit": _parse_int(t.get("deposit")),
            "monthly_rent": _parse_int(t.get("monthly_rent")),
            "lease_date": _parse_date(t.get("lease_date")),
            "fixed_date": _parse_date(t.get("fixed_date")),
            "move_in_date": _parse_date(t.get("move_in_date")),
            "priority_right": t.get("priority_right", "확인 필요"),
            "distribution_right": t.get("distribution_right", "확인 필요"),
            "source": raw.get("source"),
            "verification_status": t.get("verification_status", "확인 필요"),
        })

    documents = []
    for d in raw.get("documents", []) or []:
        documents.append({
            "document_type": d.get("document_type", "기타"),
            "document_url": d.get("document_url"),
            "source": raw.get("source"),
        })

    return {
        "case": case,
        "property": property_,
        "tenants": tenants,
        "documents": documents,
        "special_conditions": raw.get("special_conditions", []),
    }


def _to_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def _to_str(value: Any) -> str | None:
    return None if value in (None, "") else str(value)
