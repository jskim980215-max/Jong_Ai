"""수집 파이프라인: Collector → Normalizer → dedup/변경감지 → DB.

- 유니크 키 (source, case_number, item_number) 로 upsert
- 최저가/기일/상태/유찰/매각결과 변경 시 case_change_history 에 이력 저장
- CollectionLog 로 수집 결과를 관리자 페이지에 노출
- 저장 후 분석 엔진으로 analysis 갱신
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .analysis.engine import compute_and_store_analysis
from .collectors import get_collector
from .models import (
    Analysis,
    AuctionCase,
    CaseChangeHistory,
    CollectionLog,
    Document,
    Property,
    Tenant,
)
from .normalizer import normalize

# 변경 이력을 추적할 필드 (STEP 19)
_TRACKED = ("minimum_bid_price", "bid_date", "status", "failed_bid_count")


def run_collection(db: Session, collector_name: str = "sample", **collector_kwargs) -> CollectionLog:
    collector = get_collector(collector_name, **collector_kwargs)
    log = CollectionLog(collector=collector_name, status="running")
    db.add(log)
    db.flush()

    fetched = created = updated = changed = errors = 0
    try:
        for raw in collector.fetch():
            fetched += 1
            try:
                result = normalize(raw)
                outcome = _upsert_case(db, result)
                created += outcome == "created"
                updated += outcome == "updated"
                changed += outcome == "changed"
            except Exception as exc:  # noqa: BLE001 — 개별 레코드 실패는 전체를 막지 않음
                errors += 1
                log.message = f"레코드 처리 오류: {exc}"
        db.flush()
        log.status = "success"
    except Exception as exc:  # noqa: BLE001
        log.status = "failed"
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
            AuctionCase.source == c["source"],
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

    # 변경 감지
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

    # 비추적 필드 최신화
    for field, val in c.items():
        if field in _TRACKED or field in ("case_number", "item_number", "source"):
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
