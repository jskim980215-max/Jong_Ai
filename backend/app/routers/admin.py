"""관리자: 수집 트리거 + 수집상태/로그 + 변경데이터 조회."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..ingest import ingest_one, run_collection
from ..models import AuctionCase, CaseChangeHistory, CollectionLog, User
from ..providers import available_providers
from ..schemas import ManualAuctionIn, TransactionBulkIn
from ..services.market import upsert_transactions
from ..providers.registry import transaction_provider_status
from ..security import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])
settings = get_settings()


@router.get("/providers")
def providers(_: User = Depends(require_admin)):
    """등록된 Provider 목록 + 현재 활성 Provider + 실거래 Provider 상태."""
    return {
        "auction": {
            "active": settings.effective_provider,
            "available": available_providers(),
            "court_sub_provider": settings.court_auction_provider,
        },
        "transaction": transaction_provider_status(),
    }


@router.post("/auctions")
def add_auction(payload: ManualAuctionIn, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """법원사이트에서 확인한 물건을 직접 등록(관리자). 크롤링 아님 — 수동 입력."""
    raw = {k: v for k, v in payload.model_dump().items() if v is not None}
    outcome, case = ingest_one(db, raw)
    return {
        "outcome": outcome,  # created / changed / updated
        "id": case.id, "case_number": case.case_number,
        "court_name": case.court_name, "source": case.source,
        "verification_status": case.verification_status,
        "message": "등록되었습니다. 상세페이지에서 실거래가·분석이 자동 계산됩니다.",
    }


@router.post("/transactions/bulk")
def add_transactions_bulk(payload: TransactionBulkIn, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """실거래 배치 적재(캐시). GAS 수집기가 국토부 공식 API에서 받아 정제 후 전송."""
    result = upsert_transactions(db, payload.items, source=payload.source, kind=payload.kind, note=payload.note)
    return result


@router.post("/collect")
def trigger_collect(
    provider: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """수집 실행. provider 미지정 시 활성 Provider(AUCTION_DATA_PROVIDER) 사용."""
    log = run_collection(db, provider)
    return {
        "provider": log.provider, "status": log.status, "success": log.success,
        "error_code": log.error_code, "item_count": log.fetched_count,
        "created": log.created_count, "updated": log.updated_count,
        "changed": log.changed_count, "errors": log.error_count,
        "duration_ms": log.duration_ms, "message": log.message,
    }


@router.get("/status")
def status(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    last = db.scalar(select(CollectionLog).order_by(CollectionLog.id.desc()))
    total = db.scalar(select(func.count()).select_from(AuctionCase))
    return {
        "total_cases": total,
        "active_provider": settings.effective_provider,
        "last_collection": {
            "provider": last.provider if last else None,
            "status": last.status if last else None,
            "success": last.success if last else None,
            "error_code": last.error_code if last else None,
            "finished_at": last.finished_at.isoformat() if last and last.finished_at else None,
            "item_count": last.fetched_count if last else 0,
            "created": last.created_count if last else 0,
            "changed": last.changed_count if last else 0,
            "errors": last.error_count if last else 0,
            "duration_ms": last.duration_ms if last else None,
        } if last else None,
    }


@router.get("/logs")
def logs(limit: int = 50, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.scalars(select(CollectionLog).order_by(CollectionLog.id.desc()).limit(limit)).all()
    return [{
        "id": r.id, "provider": r.provider, "status": r.status, "success": r.success,
        "error_code": r.error_code,
        "request_time": r.started_at.isoformat() if r.started_at else None,
        "response_time": r.finished_at.isoformat() if r.finished_at else None,
        "duration_ms": r.duration_ms,
        "item_count": r.fetched_count, "created": r.created_count,
        "updated": r.updated_count, "changed": r.changed_count, "errors": r.error_count,
        "error_message": r.message,
    } for r in rows]


@router.get("/changes")
def changes(limit: int = 100, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.scalars(select(CaseChangeHistory).order_by(CaseChangeHistory.id.desc()).limit(limit)).all()
    out = []
    for r in rows:
        case = db.get(AuctionCase, r.auction_case_id)
        out.append({
            "case_number": case.case_number if case else None,
            "field": r.field, "old_value": r.old_value, "new_value": r.new_value,
            "changed_at": r.changed_at.isoformat() if r.changed_at else None,
        })
    return out
