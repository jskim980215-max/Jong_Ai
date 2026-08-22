"""추천 엔진: 사용자 투자조건(RecommendationProfile)에 맞는 물건 필터 + 재점수화."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .analysis.engine import compute_discount_rate, compute_investment_score
from .models import AuctionCase, RecommendationProfile


def recommend_for_profile(db: Session, profile: RecommendationProfile, limit: int = 20) -> list[dict]:
    cases = db.scalars(select(AuctionCase)).all()
    results = []
    for case in cases:
        disc = compute_discount_rate(case)  # 낮을수록 할인 큼
        # 최소 할인율(감정가 대비 하락폭) 조건: (100 - disc) >= min_discount_rate
        if profile.min_discount_rate is not None:
            if disc is None or (100 - disc) < float(profile.min_discount_rate):
                continue
        if profile.sido and case.sido != profile.sido:
            continue
        if profile.sigungu and case.sigungu != profile.sigungu:
            continue
        if profile.property_types and case.property_type not in profile.property_types:
            continue
        if profile.min_failed_bids is not None and (case.failed_bid_count or 0) < profile.min_failed_bids:
            continue
        if profile.max_investment is not None and case.minimum_bid_price and \
                case.minimum_bid_price > profile.max_investment:
            continue
        area = case.property_.exclusive_area if case.property_ else None
        if profile.min_exclusive_area is not None and (area is None or float(area) < float(profile.min_exclusive_area)):
            continue
        if profile.max_exclusive_area is not None and area is not None and float(area) > float(profile.max_exclusive_area):
            continue

        roi = float(case.analysis.estimated_roi) if case.analysis and case.analysis.estimated_roi is not None else None
        if profile.min_roi is not None and (roi is None or roi < float(profile.min_roi)):
            continue

        score = compute_investment_score(
            case, preferred_sido=profile.sido, preferred_sigungu=profile.sigungu,
            profit_result=(case.analysis.breakdown or {}).get("profit") if case.analysis else None,
        )
        results.append({
            "case_number": case.case_number,
            "property_type": case.property_type,
            "region": f"{case.sido or ''} {case.sigungu or ''}".strip(),
            "appraisal_price": case.appraisal_price,
            "minimum_bid_price": case.minimum_bid_price,
            "discount_rate": disc,
            "bid_date": case.bid_date.isoformat() if case.bid_date else None,
            "estimated_total_cost": case.analysis.estimated_total_cost if case.analysis else None,
            "estimated_profit": case.analysis.estimated_profit if case.analysis else None,
            "estimated_roi": roi,
            "investment_score": score["investment_score"],
            "risk_score": score["risk_score"],
            "case_id": case.id,
        })

    results.sort(key=lambda r: r["investment_score"], reverse=True)
    return results[:limit]
