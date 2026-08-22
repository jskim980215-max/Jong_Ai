"""STEP 9: 수집 → 저장 → 검색 → 분석 end-to-end 검증 (SQLite 인메모리)."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.ingest import run_collection
from app.models import AuctionCase, CaseChangeHistory
from app.analysis.engine import compute_discount_rate, compute_profit
from app.analysis.rights import assess_risk, build_rights_checklist


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    s = Session()
    yield s
    s.close()


def test_collect_store(db):
    log = run_collection(db, "sample")
    assert log.status == "success"
    assert log.fetched_count == 5
    assert log.created_count == 5
    assert log.error_count == 0

    cases = db.scalars(select(AuctionCase)).all()
    assert len(cases) == 5
    # 모든 레코드가 MOCK Provider 출처로 라벨링되어야 함 (실데이터로 오인 방지)
    assert all(c.source == "MOCK" for c in cases)
    assert all(c.verification_status == "샘플-데모" for c in cases)


def test_dedup_idempotent(db):
    run_collection(db, "sample")
    run_collection(db, "sample")  # 재수집해도 중복 생성 안 됨
    assert len(db.scalars(select(AuctionCase)).all()) == 5


def test_change_detection(db):
    run_collection(db, "sample")
    case = db.scalar(select(AuctionCase).where(AuctionCase.case_number == "2026타경10001"))
    # 최저가 변경 시뮬레이션 후 재수집 로직 검증
    case.minimum_bid_price = 500000000
    db.commit()

    run_collection(db, "sample")  # 샘플의 546,000,000 으로 되돌아오며 변경이력 발생
    changes = db.scalars(
        select(CaseChangeHistory).where(CaseChangeHistory.auction_case_id == case.id)
    ).all()
    assert any(c.field == "minimum_bid_price" for c in changes)


def test_discount_and_analysis(db):
    run_collection(db, "sample")
    case = db.scalar(select(AuctionCase).where(AuctionCase.case_number == "2026타경10002"))
    # 205,800,000 / 420,000,000 = 49.0%
    assert compute_discount_rate(case) == 49.0
    assert case.analysis is not None
    assert 0 <= case.analysis.investment_score <= 100
    assert case.analysis.breakdown["investment_breakdown"]["price_competitiveness"]["max"] == 30


def test_profit_calc_formula():
    r = compute_profit(
        purchase_price=200_000_000,
        appraisal_price=420_000_000,
        estimated_market_price=280_000_000,
        repair_cost=10_000_000,
    )
    # 총투자금 = 매입 + 취득세(1.3%) + 법무(0.5%) + 수리 10,000,000
    assert r["estimated_total_cost"] == 200_000_000 + 2_600_000 + 1_000_000 + 10_000_000
    assert r["estimated_sale_price"] == 280_000_000
    assert r["estimated_profit"] == r["estimated_sale_price"] - r["estimated_total_cost"]
    assert r["analysis_status"] == "예상치"
    assert "roi" in r["formula"]


def test_risk_flags_special_conditions(db):
    run_collection(db, "sample")
    land = db.scalar(select(AuctionCase).where(AuctionCase.case_number == "2026타경40555"))
    risk = assess_risk(land)
    # 법정지상권 + 분묘기지권 특이사항 → 위험 감점, flags 존재
    assert risk["risk_points"] < 15
    assert any("법정지상권" in f for f in risk["flags"])

    checklist = build_rights_checklist(land)
    # 자동판정 불가 항목은 '확인 필요'로 표기되어야 함
    daehang = next(i for i in checklist if i["item"] == "대항력")
    assert daehang["status"] == "확인 필요"


def test_search_filter_discount(db):
    from app.routers.auctions import search
    run_collection(db, "sample")
    # 최저가/감정가 60% 이하만 (Query 기본값을 우회하려 명시 인자 전달)
    results = search(
        db=db, keyword=None, property_types=None,
        max_discount_rate=60.0, schedule=None, sort="discount",
    )
    assert all((r.discount_rate or 100) <= 60.0 for r in results)
    assert len(results) >= 1
