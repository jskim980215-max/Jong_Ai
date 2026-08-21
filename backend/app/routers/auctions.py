"""경매물건 검색/상세/수익성 계산."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, select
from sqlalchemy.orm import Session, selectinload

from ..analysis.engine import compute_discount_rate, compute_investment_score, compute_profit
from ..analysis.rights import build_ai_summary, build_rights_checklist, site_visit_checklist
from ..database import get_db
from ..models import AuctionCase, Property
from ..schemas import CaseDetail, CaseSummary, ProfitInput

router = APIRouter(prefix="/api/auctions", tags=["auctions"])


@router.get("", response_model=list[CaseSummary])
def search(
    db: Session = Depends(get_db),
    sido: str | None = None,
    sigungu: str | None = None,
    eupmyeondong: str | None = None,
    court_name: str | None = None,
    keyword: str | None = Query(None, description="주소 키워드"),
    property_types: list[str] | None = Query(None),
    appraisal_min: int | None = None,
    appraisal_max: int | None = None,
    min_bid_min: int | None = None,
    min_bid_max: int | None = None,
    max_discount_rate: float | None = Query(None, description="최저가/감정가 비율 상한(예: 70 → 70% 이하)"),
    min_failed_bids: int | None = None,
    exclusive_area_min: float | None = None,
    exclusive_area_max: float | None = None,
    land_area_min: float | None = None,
    schedule: str | None = Query(None, description="this_week | this_month | upcoming"),
    bid_date_from: date | None = None,
    bid_date_to: date | None = None,
    sort: str = Query("bid_date", description="bid_date | discount | score"),
    limit: int = 50,
    offset: int = 0,
):
    stmt = select(AuctionCase).options(
        selectinload(AuctionCase.property_), selectinload(AuctionCase.analysis)
    )
    conds = []
    if sido:
        conds.append(AuctionCase.sido == sido)
    if sigungu:
        conds.append(AuctionCase.sigungu == sigungu)
    if eupmyeondong:
        conds.append(AuctionCase.eupmyeondong == eupmyeondong)
    if court_name:
        conds.append(AuctionCase.court_name == court_name)
    if keyword:
        conds.append(AuctionCase.address.ilike(f"%{keyword}%"))
    if property_types:
        conds.append(AuctionCase.property_type.in_(property_types))
    if appraisal_min is not None:
        conds.append(AuctionCase.appraisal_price >= appraisal_min)
    if appraisal_max is not None:
        conds.append(AuctionCase.appraisal_price <= appraisal_max)
    if min_bid_min is not None:
        conds.append(AuctionCase.minimum_bid_price >= min_bid_min)
    if min_bid_max is not None:
        conds.append(AuctionCase.minimum_bid_price <= min_bid_max)
    if min_failed_bids is not None:
        conds.append(AuctionCase.failed_bid_count >= min_failed_bids)

    today = date.today()
    if schedule == "this_week":
        conds.append(and_(AuctionCase.bid_date >= today, AuctionCase.bid_date <= today + timedelta(days=7)))
    elif schedule == "this_month":
        conds.append(and_(AuctionCase.bid_date >= today, AuctionCase.bid_date <= today + timedelta(days=31)))
    elif schedule == "upcoming":
        conds.append(AuctionCase.bid_date >= today)
    if bid_date_from:
        conds.append(AuctionCase.bid_date >= bid_date_from)
    if bid_date_to:
        conds.append(AuctionCase.bid_date <= bid_date_to)

    if conds:
        stmt = stmt.where(and_(*conds))

    rows = db.scalars(stmt).all()

    # 파이썬 단 후처리 필터(계산 필드: 할인율/면적)
    def area(c: AuctionCase):
        return float(c.property_.exclusive_area) if c.property_ and c.property_.exclusive_area else None

    filtered = []
    for c in rows:
        disc = compute_discount_rate(c)
        if max_discount_rate is not None and (disc is None or disc > max_discount_rate):
            continue
        a = area(c)
        if exclusive_area_min is not None and (a is None or a < exclusive_area_min):
            continue
        if exclusive_area_max is not None and a is not None and a > exclusive_area_max:
            continue
        if land_area_min is not None:
            la = float(c.property_.land_area) if c.property_ and c.property_.land_area else None
            if la is None or la < land_area_min:
                continue
        filtered.append(c)

    if sort == "discount":
        filtered.sort(key=lambda c: compute_discount_rate(c) or 999)
    elif sort == "score":
        filtered.sort(key=lambda c: (c.analysis.investment_score if c.analysis else 0), reverse=True)
    else:
        filtered.sort(key=lambda c: (c.bid_date or date.max))

    return [_to_summary(c) for c in filtered[offset: offset + limit]]


@router.get("/{case_id}", response_model=CaseDetail)
def detail(case_id: int, db: Session = Depends(get_db)):
    case = db.get(AuctionCase, case_id)
    if case is None:
        raise HTTPException(404, "물건을 찾을 수 없습니다")
    d = CaseDetail.model_validate(case)
    d.discount_rate = compute_discount_rate(case)
    d.investment_score = case.analysis.investment_score if case.analysis else None
    d.rights_checklist = build_rights_checklist(case)
    d.ai_summary = build_ai_summary(case)
    d.site_visit_checklist = site_visit_checklist()
    return d


@router.post("/{case_id}/profit")
def profit(case_id: int, payload: ProfitInput, db: Session = Depends(get_db)):
    """사용자 입력 기반 수익성/ROI 재계산(계산식·근거 포함)."""
    case = db.get(AuctionCase, case_id)
    if case is None:
        raise HTTPException(404, "물건을 찾을 수 없습니다")
    purchase = payload.purchase_price or case.minimum_bid_price
    if not purchase:
        raise HTTPException(400, "매입가격을 입력하거나 최저매각가격이 있어야 합니다")
    result = compute_profit(
        purchase_price=purchase,
        appraisal_price=case.appraisal_price,
        estimated_market_price=None,
        acquisition_tax=payload.acquisition_tax,
        legal_cost=payload.legal_cost,
        eviction_cost=payload.eviction_cost,
        repair_cost=payload.repair_cost,
        other_cost=payload.other_cost,
        estimated_sale_price=payload.estimated_sale_price,
    )
    score = compute_investment_score(case, profit_result=result)
    return {"profit": result, "investment_score": score}


def _to_summary(c: AuctionCase) -> CaseSummary:
    s = CaseSummary.model_validate(c)
    s.discount_rate = compute_discount_rate(c)
    s.investment_score = c.analysis.investment_score if c.analysis else None
    return s
