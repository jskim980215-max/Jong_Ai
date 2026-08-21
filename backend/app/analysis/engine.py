"""분석 엔진.

원칙:
- 모든 점수/금액에 **근거(breakdown)와 계산식(formula)**을 함께 산출한다.
- 확인 불가한 값은 추정하지 않고 None + "확인 필요"로 둔다.
- 세금/비용을 정확히 산정 못하면 analysis_status="예상치"로 표기.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Analysis, AuctionCase
from .rights import assess_risk

# 간이 취득세율(주택 표준 세율의 대략치, 실제는 금액/유형/다주택 여부에 따라 상이 → 예상치)
_DEFAULT_ACQUISITION_TAX_RATE = 0.013   # 1.3% (예상치, 실제 확인 필요)
_DEFAULT_LEGAL_RATE = 0.005            # 법무/등기 대략 0.5% (예상치)


def compute_discount_rate(case: AuctionCase) -> float | None:
    """할인율(%) = 최저매각가격 / 감정가 × 100."""
    if case.appraisal_price and case.minimum_bid_price:
        return round(case.minimum_bid_price / case.appraisal_price * 100, 1)
    return None


def compute_profit(
    *,
    purchase_price: int,
    appraisal_price: int | None,
    estimated_market_price: int | None,
    acquisition_tax: int | None = None,
    legal_cost: int | None = None,
    eviction_cost: int | None = None,
    repair_cost: int | None = None,
    other_cost: int | None = None,
    estimated_sale_price: int | None = None,
) -> dict:
    """총투자금·예상수익·ROI 계산. 각 항목에 계산식/근거 표시.

    총투자금 = 매입가 + 취득세 + 법무비 + 명도비 + 수리비 + 기타
    예상수익 = 예상매도가 − 총투자금
    ROI(%)   = 예상수익 / 총투자금 × 100
    """
    notes: list[str] = []

    if acquisition_tax is None:
        acquisition_tax = round(purchase_price * _DEFAULT_ACQUISITION_TAX_RATE)
        notes.append(f"취득세 예상치 = 매입가×{_DEFAULT_ACQUISITION_TAX_RATE*100:.1f}% (실제 세율 확인 필요)")
    if legal_cost is None:
        legal_cost = round(purchase_price * _DEFAULT_LEGAL_RATE)
        notes.append(f"법무비 예상치 = 매입가×{_DEFAULT_LEGAL_RATE*100:.1f}% (실제 비용 확인 필요)")
    eviction_cost = eviction_cost or 0
    repair_cost = repair_cost or 0
    other_cost = other_cost or 0

    total_cost = purchase_price + acquisition_tax + legal_cost + eviction_cost + repair_cost + other_cost

    # 예상 매도가: 사용자 입력 > 예상시세 > 감정가 순
    sale_price = estimated_sale_price or estimated_market_price or appraisal_price
    if estimated_sale_price:
        sale_basis = "사용자 입력"
    elif estimated_market_price:
        sale_basis = "예상시세(주변 실거래 기반, 확인 필요)"
    elif appraisal_price:
        sale_basis = "감정가 대용(실거래 확인 필요)"
        notes.append("예상 매도가를 감정가로 대용함 — 주변 실거래가 확인 필요")
    else:
        sale_basis = "데이터 없음"

    profit = roi = None
    if sale_price is not None:
        profit = sale_price - total_cost
        roi = round(profit / total_cost * 100, 2) if total_cost else None

    return {
        "purchase_price": purchase_price,
        "acquisition_tax": acquisition_tax,
        "legal_cost": legal_cost,
        "eviction_cost": eviction_cost,
        "repair_cost": repair_cost,
        "other_cost": other_cost,
        "estimated_total_cost": total_cost,
        "estimated_sale_price": sale_price,
        "estimated_sale_basis": sale_basis,
        "estimated_profit": profit,
        "estimated_roi": roi,
        "analysis_status": "예상치",
        "formula": {
            "total_cost": "매입가 + 취득세 + 법무비 + 명도비 + 수리비 + 기타",
            "profit": "예상매도가 − 총투자금",
            "roi": "예상수익 ÷ 총투자금 × 100",
        },
        "notes": notes + ["세금·비용은 예상치이며 실제 비용은 별도 확인 필요"],
    }


def compute_investment_score(
    case: AuctionCase,
    *,
    preferred_sido: str | None = None,
    preferred_sigungu: str | None = None,
    profit_result: dict | None = None,
) -> dict:
    """투자 참고점수(100점). 각 항목 근거를 함께 반환.

    가격경쟁력 30 / 지역성 20 / 유찰 10 / 수익성 25 / 위험도 15
    """
    breakdown: dict[str, dict] = {}

    # 1) 가격 경쟁력 30 — 할인율(감정가 대비 최저가)이 낮을수록 고득점
    disc = compute_discount_rate(case)
    if disc is None:
        price_score = 0
        price_reason = "감정가/최저가 데이터 없음 → 0점 (확인 필요)"
    else:
        # 할인율 100%(할인없음)→0점, 40% 이하→만점
        price_score = round(max(0, min(30, (100 - disc) / 60 * 30)))
        price_reason = f"최저가/감정가 = {disc}% → (100−{disc})/60×30"
    breakdown["price_competitiveness"] = {"score": price_score, "max": 30, "reason": price_reason}

    # 2) 지역성 20 — 선호지역 일치도
    if not preferred_sido:
        region_score = 10
        region_reason = "선호지역 미설정 → 기본 10/20 (프로필 설정 시 재계산)"
    elif case.sido == preferred_sido and (not preferred_sigungu or case.sigungu == preferred_sigungu):
        region_score = 20
        region_reason = f"선호지역({preferred_sido} {preferred_sigungu or ''}) 완전 일치"
    elif case.sido == preferred_sido:
        region_score = 14
        region_reason = f"시/도({preferred_sido}) 일치, 시/군/구 불일치"
    else:
        region_score = 4
        region_reason = "선호지역과 불일치"
    breakdown["locality"] = {"score": region_score, "max": 20, "reason": region_reason}

    # 3) 유찰 10 — 1~2회를 적정으로 봄(과도한 유찰은 하자 신호)
    fb = case.failed_bid_count or 0
    fb_map = {0: 5, 1: 9, 2: 10, 3: 7}
    fail_score = fb_map.get(fb, 4)
    breakdown["failed_bids"] = {
        "score": fail_score, "max": 10,
        "reason": f"유찰 {fb}회 → 적정(1~2회) 가점, 과다 유찰은 감점",
    }

    # 4) 수익성 25 — ROI 기반
    if profit_result and profit_result.get("estimated_roi") is not None:
        roi = profit_result["estimated_roi"]
        profit_score = round(max(0, min(25, roi / 30 * 25)))
        profit_reason = f"예상 ROI {roi}% → ROI/30×25 (예상치)"
    else:
        profit_score = 0
        profit_reason = "수익성 입력값 부족 → 0점 (사용자 입력 시 재계산)"
    breakdown["profitability"] = {"score": profit_score, "max": 25, "reason": profit_reason}

    # 5) 위험도 15 — 위험요소 적을수록 고득점 (rights.assess_risk)
    risk = assess_risk(case)
    risk_score = risk["risk_points"]  # 0~15 (높을수록 안전)
    breakdown["risk"] = {"score": risk_score, "max": 15, "reason": risk["reason"], "flags": risk["flags"]}

    total = price_score + region_score + fail_score + profit_score + risk_score
    return {"investment_score": total, "risk_score": risk_score, "breakdown": breakdown}


def compute_and_store_analysis(db: Session, case: AuctionCase) -> Analysis:
    """저장용 기본 분석 산출(사용자 입력 없는 기본 시나리오)."""
    purchase = case.minimum_bid_price
    profit_result = None
    if purchase:
        profit_result = compute_profit(
            purchase_price=purchase,
            appraisal_price=case.appraisal_price,
            estimated_market_price=None,  # 실거래 미연동 → None (확인 필요)
        )

    score = compute_investment_score(case, profit_result=profit_result)

    analysis = case.analysis or Analysis(auction_case_id=case.id)
    if profit_result:
        analysis.estimated_acquisition_cost = profit_result["acquisition_tax"]
        analysis.estimated_tax = profit_result["acquisition_tax"]
        analysis.estimated_repair_cost = profit_result["repair_cost"]
        analysis.estimated_total_cost = profit_result["estimated_total_cost"]
        analysis.estimated_sale_price = profit_result["estimated_sale_price"]
        analysis.estimated_profit = profit_result["estimated_profit"]
        analysis.estimated_roi = profit_result["estimated_roi"]
    analysis.investment_score = score["investment_score"]
    analysis.risk_score = score["risk_score"]
    analysis.analysis_status = "예상치"
    analysis.breakdown = {
        "discount_rate": compute_discount_rate(case),
        "investment_breakdown": score["breakdown"],
        "profit": profit_result,
    }
    if case.analysis is None:
        db.add(analysis)
    return analysis
