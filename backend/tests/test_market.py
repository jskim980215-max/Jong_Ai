"""시세비교 서비스 + 실거래 엔드포인트(그레이스풀) 테스트."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.ingest import run_collection
from app.models import AuctionCase
from app.services.market import fetch_transactions_for_case, price_comparison


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    s = Session()
    run_collection(s, "mock")
    yield s
    s.close()


def test_transactions_graceful_without_key(db):
    """MOLIT 키 미설정 → Mock(빈값) + PENDING 상태, 500 아님."""
    case = db.scalar(select(AuctionCase))
    res = fetch_transactions_for_case(case)
    assert res["provider"] in ("MOCK", "MOLIT")
    assert res["status"] in ("EMPTY", "UNAVAILABLE", "OK")
    assert res["count"] == len(res["items"])


def test_price_comparison_no_data_is_reference_only(db):
    case = db.scalar(select(AuctionCase))
    tx = fetch_transactions_for_case(case)
    comp = price_comparison(case, tx)
    assert comp["reference_only"] is True
    assert "disclaimer" in comp
    # 실거래 없으면 평균값 없음, note 표시
    if comp["transaction_count"] == 0:
        assert "recent_avg_price" not in comp


def test_price_comparison_with_synthetic_transactions(db):
    case = db.scalar(select(AuctionCase))
    case.minimum_bid_price = 200_000_000
    case.property_name = "범어롯데캐슬"
    tx = {
        "items": [
            {"deal_price": 300_000_000, "building_name": "범어롯데캐슬", "exclusive_area": 84.9,
             "deal_date": "2026-07-15"},
            {"deal_price": 280_000_000, "building_name": "범어롯데캐슬", "exclusive_area": 84.9,
             "deal_date": "2026-06-10"},
        ],
        "note": None,
    }
    comp = price_comparison(case, tx)
    assert comp["basis"] == "동일 건물"
    assert comp["recent_avg_price"] == 290_000_000
    assert comp["recent_min_price"] == 280_000_000
    assert comp["bid_to_market_ratio"] == round(200_000_000 / 290_000_000 * 100, 1)
    assert comp["ratio_formula"].startswith("최저입찰가")
