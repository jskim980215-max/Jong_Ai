"""실거래 캐시(market_transactions) 적재 + 캐시 우선 조회 테스트."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.ingest import ingest_one
from app.models import MarketTransaction, RawIngest
from app.services.market import fetch_transactions_for_case, upsert_transactions


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    yield s
    s.close()


def _tx(**over):
    base = dict(legal_dong_code="2726010100", legal_dong="범어동", building_name="범어롯데캐슬",
                exclusive_area=84.9, floor="12", deal_price=750_000_000, deal_date="2024-01-15",
                source="MOLIT_GAS")
    base.update(over)
    return base


def test_bulk_upsert_dedup(db):
    r1 = upsert_transactions(db, [_tx(), _tx(), _tx(deal_price=760_000_000)])
    assert r1["received"] == 3 and r1["created"] == 2  # 동일 2건 dedup → 1건, 다른 1건 → 2건
    # 재전송해도 중복 안 쌓임
    r2 = upsert_transactions(db, [_tx()])
    assert r2["created"] == 0 and r2["skipped"] == 1
    assert db.scalar(select(func.count()).select_from(MarketTransaction)) == 2
    assert db.scalar(select(func.count()).select_from(RawIngest)) == 2  # 스냅샷 2회


def test_cache_first_read(db):
    # 캐시에 실거래 적재
    upsert_transactions(db, [_tx(), _tx(deal_price=780_000_000, deal_date="2024-01-20")])
    # 범어동 아파트 물건 등록
    _, case = ingest_one(db, dict(
        case_number="2026타경10001", court_name="대구지방법원", property_type="아파트",
        legal_dong_code="2726010100", eupmyeondong="범어동",
        appraisal_price=780_000_000, minimum_bid_price=546_000_000,
        property={"exclusive_area": 84.97},
    ))
    res = fetch_transactions_for_case(case, db=db)
    assert res["provider"] == "CACHE(MOLIT)"
    assert res["status"] == "OK" and res["count"] == 2


def test_no_cache_falls_back_gracefully(db):
    # 캐시 없음 + 법정동코드 없음 → Mock(빈값), 500 아님
    _, case = ingest_one(db, dict(
        case_number="2026타경9999", court_name="서울중앙지방법원", property_type="아파트",
        appraisal_price=100_000_000, minimum_bid_price=80_000_000,
    ))
    res = fetch_transactions_for_case(case, db=db)
    assert res["status"] in ("EMPTY", "UNAVAILABLE", "OK")
