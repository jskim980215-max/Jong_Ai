"""정규화 단위 테스트: 가격/날짜/주소/좌표 + 잘못된 값 처리."""
from __future__ import annotations

from datetime import date, datetime

from app.normalizer import normalize


def _raw(**over):
    base = {
        "source": "TEST", "case_number": "2026타경1", "item_number": "1",
        "court_name": "서울중앙지방법원",
        "address": "서울특별시 강남구 역삼동 1",
        "appraisal_price": "1,000,000원", "minimum_bid_price": 800000,
        "bid_date": "2026-09-01",
    }
    base.update(over)
    return base


def test_price_won_normalization():
    c = normalize(_raw())["case"]
    assert c["appraisal_price"] == 1000000   # 콤마·'원' 제거
    assert c["minimum_bid_price"] == 800000


def test_date_formats():
    assert normalize(_raw(bid_date="2026.09.01"))["case"]["bid_date"] == date(2026, 9, 1)
    assert normalize(_raw(bid_date="2026/09/01"))["case"]["bid_date"] == date(2026, 9, 1)


def test_bad_price_becomes_none_not_invented():
    c = normalize(_raw(appraisal_price="협의"))["case"]
    assert c["appraisal_price"] is None   # 파싱 불가 → 추정 없이 None


def test_bad_date_becomes_none():
    c = normalize(_raw(bid_date="미정"))["case"]
    assert c["bid_date"] is None


def test_address_split_when_missing_region():
    c = normalize(_raw())["case"]
    assert c["sido"] == "서울특별시"
    assert c["sigungu"] == "강남구"


def test_explicit_region_preserved():
    c = normalize(_raw(sido="부산광역시", sigungu="해운대구"))["case"]
    assert c["sido"] == "부산광역시" and c["sigungu"] == "해운대구"


def test_new_fields_passthrough():
    c = normalize(_raw(
        property_name="역삼자이", bid_deposit="80,000원",
        distribution_demand_deadline="2026-08-01", latitude=37.5, longitude=127.03,
        collected_at="2026-08-21T10:00:00", data_version="v2",
    ))["case"]
    assert c["property_name"] == "역삼자이"
    assert c["bid_deposit"] == 80000
    assert c["distribution_demand_deadline"] == date(2026, 8, 1)
    assert c["latitude"] == 37.5 and c["longitude"] == 127.03
    assert c["collected_at"] == datetime(2026, 8, 21, 10, 0, 0)
    assert c["data_version"] == "v2"


def test_failed_bid_count_defaults_zero():
    assert normalize(_raw())["case"]["failed_bid_count"] == 0
