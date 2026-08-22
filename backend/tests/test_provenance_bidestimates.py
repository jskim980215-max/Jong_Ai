"""3·4단계: provenance 기록 + 낙찰가 시나리오 테스트."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.analysis.engine import compute_bid_estimates
from app.database import Base
from app.ingest import ingest_one
from app.models import AnalysisProvenance, AuctionCase, BidEstimate


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    yield s
    s.close()


def test_bid_estimates_scenarios():
    class C:  # 가벼운 스텁
        appraisal_price = 1000
        minimum_bid_price = 700
    rows = compute_bid_estimates(C())
    by = {r["scenario"]: r for r in rows}
    assert by["conservative"]["estimated_price"] == 700          # 최저가
    assert by["base"]["estimated_price"] == 775                  # 700 + 300*0.25
    assert by["aggressive"]["estimated_price"] == 880            # 700 + 300*0.6
    assert by["conservative"]["rate_vs_appraisal"] == 70.0
    assert all("추정치" in r["basis"] for r in rows)


def test_missing_prices_no_estimate():
    class C:
        appraisal_price = None
        minimum_bid_price = 700
    assert compute_bid_estimates(C()) == []                     # 데이터 없으면 생성 안 함


def test_ingest_stores_provenance_and_estimates(db):
    _, case = ingest_one(db, dict(
        case_number="2026타경1", court_name="대구지방법원", property_type="아파트",
        appraisal_price=800_000_000, minimum_bid_price=560_000_000,
    ))
    provs = db.scalars(select(AnalysisProvenance).where(AnalysisProvenance.auction_case_id == case.id)).all()
    fields = {p.field for p in provs}
    assert {"discount_rate", "investment_score", "estimated_roi"} <= fields
    assert all(p.formula for p in provs)                        # 계산식 기록

    bids = db.scalars(select(BidEstimate).where(BidEstimate.auction_case_id == case.id)).all()
    assert {b.scenario for b in bids} == {"conservative", "base", "aggressive"}


def test_recompute_replaces_not_duplicates(db):
    raw = dict(case_number="2026타경2", court_name="서울중앙지방법원", property_type="아파트",
               appraisal_price=500_000_000, minimum_bid_price=400_000_000)
    _, case = ingest_one(db, raw)
    _, case = ingest_one(db, raw)  # 재수집 → provenance/bid_estimates 중복 안 쌓임
    provs = db.scalars(select(AnalysisProvenance).where(AnalysisProvenance.auction_case_id == case.id)).all()
    bids = db.scalars(select(BidEstimate).where(BidEstimate.auction_case_id == case.id)).all()
    assert len(bids) == 3
    assert len([p for p in provs if p.field == "investment_score"]) == 1
