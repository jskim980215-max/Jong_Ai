"""일일 리포트 API — '오늘의 추천 경매' (앱 안 일일 리포트)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import DailyReport, User
from ..security import get_current_user
from ..services.daily_report import get_or_create_today

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _serialize(r: DailyReport) -> dict:
    return {
        "report_date": r.report_date.isoformat(),
        "generated_at": r.generated_at.isoformat() if r.generated_at else None,
        "summary": r.summary or {},
        "items": r.items or [],
        "count": len(r.items or []),
    }


@router.get("/daily")
def daily(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """오늘자 리포트. 없으면 생성(하루 1회)."""
    return _serialize(get_or_create_today(db, user.id))


@router.post("/daily/refresh")
def refresh(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """오늘자 리포트 강제 재생성(최신 데이터 반영)."""
    return _serialize(get_or_create_today(db, user.id, force=True))


@router.get("/daily/history")
def history(limit: int = 30, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """지난 리포트 목록(날짜/요약)."""
    rows = db.scalars(
        select(DailyReport).where(DailyReport.user_id == user.id)
        .order_by(DailyReport.report_date.desc()).limit(limit)
    ).all()
    return [{
        "report_date": r.report_date.isoformat(),
        "generated_at": r.generated_at.isoformat() if r.generated_at else None,
        "summary": r.summary or {},
        "count": len(r.items or []),
    } for r in rows]
