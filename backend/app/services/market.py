"""시세/실거래가 서비스 계층 (수집·분석 로직을 라우터에서 분리 → scheduler 확장 대비).

외부 Provider 실패가 전체 서비스 장애로 이어지지 않도록 ProviderError 를 잡아
graceful 상태(status)로 반환한다. 실 데이터가 없으면 '참고용/데이터 없음'으로 표시.
"""
from __future__ import annotations

from statistics import mean

from ..models import AuctionCase
from ..providers import ProviderError
from ..providers.registry import get_transaction_provider, transaction_provider_status
from ..providers.transactions import Transaction, TransactionSearchParams


def fetch_transactions_for_case(case: AuctionCase, *, months: int = 3) -> dict:
    """경매물건 인접 실거래 조회. 반환: {status, provider, items[], note}."""
    status = transaction_provider_status()
    provider = get_transaction_provider()

    # 전용면적 ±20% 범위로 유사면적 필터
    area = float(case.property_.exclusive_area) if case.property_ and case.property_.exclusive_area else None
    params = TransactionSearchParams(
        sido=case.sido, sigungu=case.sigungu, eupmyeondong=case.eupmyeondong,
        legal_dong_code=case.legal_dong_code, property_type=case.property_type,
        exclusive_area_min=area * 0.8 if area else None,
        exclusive_area_max=area * 1.2 if area else None,
    )
    try:
        items = provider.get_transactions(params)
        return {
            "status": "OK" if items else "EMPTY",
            "provider": provider.name,
            "provider_state": status["state"],
            "count": len(items),
            "items": [t.model_dump() for t in items],
            "note": status.get("note"),
        }
    except ProviderError as exc:
        # 외부 API 오류 → 사용자엔 안전 메시지, 서비스는 계속
        return {
            "status": "UNAVAILABLE",
            "provider": provider.name,
            "provider_state": status["state"],
            "error_code": exc.code,
            "count": 0,
            "items": [],
            "note": exc.user_message,
        }


def _same_building(case: AuctionCase, t: Transaction) -> bool:
    name = case.property_name or ""
    return bool(t.building_name and name and t.building_name in name)


def price_comparison(case: AuctionCase, tx_result: dict) -> dict:
    """감정가/최저입찰가 vs 실거래 시세 비교. 근거·계산식 표시, 보장 표현 금지."""
    items = [Transaction(**t) for t in tx_result.get("items", [])]

    # 동일 건물 우선, 없으면 인접 지역 전체
    same = [t for t in items if _same_building(case, t) and t.deal_price]
    basis_items = same or [t for t in items if t.deal_price]
    prices = [t.deal_price for t in basis_items if t.deal_price]

    comp: dict = {
        "appraisal_price": case.appraisal_price,
        "minimum_bid_price": case.minimum_bid_price,
        "basis": "동일 건물" if same else ("인접 지역" if basis_items else "데이터 없음"),
        "transaction_count": len(prices),
        "reference_only": True,
        "disclaimer": "실거래 기반 참고용 추정치이며 투자수익을 보장하지 않습니다. 실제 시세·권리관계는 직접 확인하세요.",
    }
    if prices:
        avg = round(mean(prices))
        comp.update({
            "recent_avg_price": avg,
            "recent_min_price": min(prices),
            "recent_max_price": max(prices),
            "latest_deal": basis_items[0].model_dump() if basis_items else None,
        })
        if case.minimum_bid_price and avg:
            comp["bid_to_market_ratio"] = round(case.minimum_bid_price / avg * 100, 1)
            comp["ratio_formula"] = "최저입찰가 ÷ 최근 실거래 평균 × 100"
            comp["gap_vs_market"] = avg - case.minimum_bid_price
    else:
        comp["note"] = tx_result.get("note") or "실거래 데이터 없음 (확인 필요)"
    return comp
