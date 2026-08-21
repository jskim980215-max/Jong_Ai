"""관리자: 수집 트리거 + 수집상태/로그 + 변경데이터 조회."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..ingest import run_collection
from ..models import AuctionCase, CaseChangeHistory, CollectionLog, User
from ..security import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])
settings = get_settings()


@router.post("/collect")
def trigger_collect(collector: str | None = None, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    log = run_collection(db, collector or settings.default_collector)
    return {
        "collector": log.collector, "status": log.status,
        "fetched": log.fetched_count, "created": log.created_count,
        "updated": log.updated_count, "changed": log.changed_count,
        "errors": log.error_count, "message": log.message,
    }


@router.get("/status")
def status(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    last = db.scalar(select(CollectionLog).order_by(CollectionLog.id.desc()))
    total = db.scalar(select(func.count()).select_from(AuctionCase))
    return {
        "total_cases": total,
        "last_collection": {
            "collector": last.collector if last else None,
            "status": last.status if last else None,
            "finished_at": last.finished_at.isoformat() if last and last.finished_at else None,
            "fetched": last.fetched_count if last else 0,
            "created": last.created_count if last else 0,
            "changed": last.changed_count if last else 0,
            "errors": last.error_count if last else 0,
        } if last else None,
    }


@router.get("/logs")
def logs(limit: int = 50, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.scalars(select(CollectionLog).order_by(CollectionLog.id.desc()).limit(limit)).all()
    return [{
        "id": r.id, "collector": r.collector, "status": r.status,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "finished_at": r.finished_at.isoformat() if r.finished_at else None,
        "fetched": r.fetched_count, "created": r.created_count,
        "updated": r.updated_count, "changed": r.changed_count, "errors": r.error_count,
        "message": r.message,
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
