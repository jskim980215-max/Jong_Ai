"""시세/실거래가 서비스 계층 (수집·분석 로직을 라우터에서 분리 → scheduler 확장 대비).

외부 Provider 실패가 전체 서비스 장애로 이어지지 않도록 ProviderError 를 잡아
graceful 상태(status)로 반환한다. 실 데이터가 없으면 '참고용/데이터 없음'으로 표시.
"""
from __future__ import annotations

from datetime import date as _date
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AuctionCase, MarketTransaction, RawIngest
from ..providers import ProviderError
from ..providers.registry import get_transaction_provider, transaction_provider_status
from ..providers.transactions import Transaction, TransactionSearchParams


def _dedup_key(t: dict) -> str:
    """실거래 1건의 고유 키(중복 방지)."""
    parts = [str(t.get(k, "")) for k in
             ("deal_date", "legal_dong", "building_name", "exclusive_area", "floor", "deal_price")]
    return "|".join(parts)


def upsert_transactions(db: Session, items: list[dict], *, source: str = "MOLIT",
                        kind: str = "molit_apt_trade", note: str | None = None) -> dict:
    """실거래 배치를 캐시 테이블에 upsert (dedup). 원본 스냅샷도 raw_ingests에 기록."""
    db.add(RawIngest(source=source, kind=kind, item_count=len(items),
                     payload={"sample": items[:3], "count": len(items)}, note=note))
    created = skipped = 0
    seen: set[str] = set()
    for it in items:
        key = _dedup_key(it)
        if key in seen:
            continue
        seen.add(key)
        exists = db.scalar(select(MarketTransaction.id).where(MarketTransaction.dedup_key == key))
        if exists:
            skipped += 1
            continue
        db.add(MarketTransaction(
            dedup_key=key,
            sigungu=it.get("sigungu"), legal_dong_code=it.get("legal_dong_code"),
            legal_dong=it.get("legal_dong"), road_name=it.get("road_name"),
            building_name=it.get("building_name"), building_number=it.get("building_number"),
            address=it.get("address"), property_type=it.get("property_type"),
            exclusive_area=it.get("exclusive_area"), floor=it.get("floor"),
            build_year=it.get("build_year"), deal_price=it.get("deal_price"),
            deal_date=_parse_date(it.get("deal_date")), deal_type=it.get("deal_type"),
            canceled=bool(it.get("canceled", False)),
            source=source, source_url=it.get("source_url"),
        ))
        created += 1
    db.commit()
    return {"received": len(items), "created": created, "skipped": skipped}


def _parse_date(v):
    if not v:
        return None
    if isinstance(v, _date):
        return v
    try:
        y, m, d = str(v)[:10].split("-")
        return _date(int(y), int(m), int(d))
    except (ValueError, AttributeError):
        return None


def _transactions_from_cache(db: Session, case: AuctionCase) -> list[Transaction]:
    """market_transactions 캐시에서 물건 인근 실거래 조회 (외부 API 호출 없이)."""
    lawd = (case.legal_dong_code or "")[:5]
    if not lawd:
        return []
    stmt = select(MarketTransaction).where(
        MarketTransaction.legal_dong_code.like(f"{lawd}%"),
        MarketTransaction.canceled.is_(False),
    )
    if case.eupmyeondong:
        stmt = stmt.where(MarketTransaction.legal_dong == case.eupmyeondong)
    area = float(case.property_.exclusive_area) if case.property_ and case.property_.exclusive_area else None
    rows = db.scalars(stmt.order_by(MarketTransaction.deal_date.desc()).limit(300)).all()
    out = []
    for r in rows:
        if area and r.exclusive_area and not (area * 0.8 <= float(r.exclusive_area) <= area * 1.2):
            continue
        out.append(Transaction(
            sigungu=r.sigungu, legal_dong=r.legal_dong, road_name=r.road_name,
            building_name=r.building_name, building_number=r.building_number, address=r.address,
            property_type=r.property_type,
            exclusive_area=float(r.exclusive_area) if r.exclusive_area is not None else None,
            floor=r.floor, build_year=r.build_year, deal_price=r.deal_price,
            deal_date=r.deal_date, deal_type=r.deal_type, canceled=r.canceled,
            source=r.source, source_url=r.source_url,
        ))
    return out


def fetch_transactions_for_case(case: AuctionCase, *, months: int = 3, db: Session | None = None) -> dict:
    """경매물건 인접 실거래 조회. 캐시(market_transactions) 우선, 없으면 외부 Provider.

    반환: {status, provider, items[], note}.
    """
    # 1) 캐시 우선 (GAS가 미리 적재해 둔 실거래) — 외부 호출·콜드스타트 회피
    if db is not None:
        cached = _transactions_from_cache(db, case)
        if cached:
            return {
                "status": "OK", "provider": "CACHE(MOLIT)", "provider_state": "READY",
                "count": len(cached), "items": [t.model_dump() for t in cached],
                "note": "캐시된 국토부 실거래 (사전 수집)",
            }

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
