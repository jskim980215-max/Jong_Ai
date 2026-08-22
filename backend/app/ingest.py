"""수집 파이프라인: Provider → (표준 DTO) → dedup/변경감지 → DB.

흐름:
  Provider.search_auctions()  →  NormalizedAuction[]  →  to_ingest_dict()
    →  _upsert_case()  →  DB(+ 변경이력) + Analysis 갱신
  →  CollectionLog(provider/requestTime/responseTime/success/errorCode/itemCount)

중복 식별자: (법원, 사건번호, 물건번호) — Provider 가 달라도 동일 물건은 병합.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .analysis.engine import compute_and_store_analysis
from .config import get_settings
from .models import (
    AuctionCase,
    CaseChangeHistory,
    CollectionLog,
    Document,
    Property,
    Tenant,
)
from .normalizer import normalize
from .providers import AuctionSearchParams, ProviderError, get_provider

# 변경 이력을 추적할 필드 (STEP 19)
_TRACKED = ("minimum_bid_price", "bid_date", "status", "failed_bid_count", "sale_status")
# upsert 시 덮어쓰지 않을 키(식별자/추적필드)
_SKIP_ON_UPDATE = {"case_number", "item_number", "court_name", *_TRACKED}


def ingest_one(db: Session, raw: dict, *, source: str = "MANUAL",
               verification_status: str = "운영자 입력(법원사이트 확인)") -> tuple[str, AuctionCase]:
    """단건 수동 입력(법원사이트에서 확인한 물건)을 정규화→upsert→분석 후 저장.

    크롤링이 아니라 사람이 확인해 입력한 데이터. 출처를 라벨링한다.
    """
    raw = {**raw, "source": source, "verification_status": verification_status}
    result = normalize(raw)
    outcome = _upsert_case(db, result)
    case = db.scalar(
        select(AuctionCase).where(
            AuctionCase.court_name == result["case"].get("court_name"),
            AuctionCase.case_number == result["case"]["case_number"],
            AuctionCase.item_number == result["case"]["item_number"],
        )
    )
    db.commit()
    return outcome, case


def run_collection(
    db: Session,
    provider_name: str | None = None,
    *,
    params: AuctionSearchParams | None = None,
    **provider_kwargs,
) -> CollectionLog:
    """활성 Provider로 수집 실행. provider_name 미지정 시 설정값(mock) 사용.

    (하위호환) 기존 호출 run_collection(db, "sample") 은 mock 으로 매핑된다.
    """
    resolved = provider_name or get_settings().effective_provider
    log = CollectionLog(provider=resolved, collector=resolved, status="running")
    db.add(log)
    db.flush()

    fetched = created = updated = changed = errors = 0
    try:
        provider = get_provider(provider_name, **provider_kwargs)
        items = provider.search_auctions(params or AuctionSearchParams())
        for auction in items:
            fetched += 1
            try:
                outcome = _upsert_case(db, auction.to_ingest_dict())
                created += outcome == "created"
                updated += outcome == "updated"
                changed += outcome == "changed"
            except Exception as exc:  # noqa: BLE001 — 개별 레코드 실패는 전체를 막지 않음
                errors += 1
                log.message = f"레코드 처리 오류: {exc}"
        db.flush()
        log.success = errors == 0
        log.status = "success" if errors == 0 else "success"  # 부분성공도 success 로 두고 error_count 노출
    except ProviderError as exc:
        # Provider 계층의 알려진 오류(미구현/설정/타임아웃 등)를 코드로 기록
        log.status = "failed"
        log.success = False
        log.error_code = exc.code
        log.message = str(exc)
        errors += 1
    except Exception as exc:  # noqa: BLE001
        log.status = "failed"
        log.success = False
        log.error_code = "UNEXPECTED"
        log.message = str(exc)
        errors += 1

    log.fetched_count = fetched
    log.created_count = created
    log.updated_count = updated
    log.changed_count = changed
    log.error_count = errors
    log.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(log)
    return log


def _upsert_case(db: Session, result: dict) -> str:
    c = result["case"]
    existing = db.scalar(
        select(AuctionCase).where(
            AuctionCase.court_name == c.get("court_name"),
            AuctionCase.case_number == c["case_number"],
            AuctionCase.item_number == c["item_number"],
        )
    )

    if existing is None:
        case = AuctionCase(**c)
        db.add(case)
        db.flush()
        _sync_children(db, case, result)
        compute_and_store_analysis(db, case)
        return "created"

    # 변경 감지 (기존 데이터를 무조건 삭제하지 않고 이력 저장)
    had_change = False
    for field in _TRACKED:
        old = getattr(existing, field)
        new = c.get(field)
        if new is not None and str(old) != str(new):
            db.add(CaseChangeHistory(
                auction_case_id=existing.id, field=field,
                old_value=str(old), new_value=str(new),
            ))
            setattr(existing, field, new)
            had_change = True

    # 비추적 필드 최신화 (식별자/추적필드 제외)
    for field, val in c.items():
        if field in _SKIP_ON_UPDATE:
            continue
        if val is not None:
            setattr(existing, field, val)
    existing.last_seen_at = datetime.utcnow()

    _sync_children(db, existing, result)
    db.flush()
    compute_and_store_analysis(db, existing)
    return "changed" if had_change else "updated"


def _sync_children(db: Session, case: AuctionCase, result: dict) -> None:
    # property (1:1)
    if result["property"] is not None:
        if case.property_ is None:
            db.add(Property(auction_case_id=case.id, **result["property"]))
        else:
            for k, v in result["property"].items():
                setattr(case.property_, k, v)

    # tenants / documents: 단순화 위해 재구성 (MVP)
    for t in list(case.tenants):
        db.delete(t)
    case.tenants.clear()
    for t in result["tenants"]:
        db.add(Tenant(auction_case_id=case.id, **t))

    existing_doc_types = {d.document_type for d in case.documents}
    for d in result["documents"]:
        if d["document_type"] not in existing_doc_types:
            db.add(Document(auction_case_id=case.id, **d))
