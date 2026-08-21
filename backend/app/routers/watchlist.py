"""관심물건 + 인앱 알림 조회."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AuctionCase, User, Watchlist
from ..notifications.service import get_inapp_notifications
from ..schemas import WatchlistIn
from ..security import get_current_user

router = APIRouter(prefix="/api", tags=["watchlist"])


@router.get("/watchlist")
def list_watchlist(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(Watchlist).where(Watchlist.user_id == user.id)).all()
    out = []
    for w in rows:
        case = db.get(AuctionCase, w.auction_case_id)
        out.append({
            "auction_case_id": w.auction_case_id,
            "case_number": case.case_number if case else None,
            "memo": w.memo,
            "alert_enabled": w.alert_enabled,
        })
    return out


@router.post("/watchlist")
def add_watchlist(payload: WatchlistIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if db.get(AuctionCase, payload.auction_case_id) is None:
        raise HTTPException(404, "물건을 찾을 수 없습니다")
    existing = db.scalar(
        select(Watchlist).where(
            Watchlist.user_id == user.id, Watchlist.auction_case_id == payload.auction_case_id
        )
    )
    if existing:
        existing.memo = payload.memo
        existing.alert_enabled = payload.alert_enabled
    else:
        db.add(Watchlist(
            user_id=user.id, auction_case_id=payload.auction_case_id,
            memo=payload.memo, alert_enabled=payload.alert_enabled,
        ))
    db.commit()
    return {"ok": True}


@router.delete("/watchlist/{case_id}")
def remove_watchlist(case_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    w = db.scalar(
        select(Watchlist).where(Watchlist.user_id == user.id, Watchlist.auction_case_id == case_id)
    )
    if w:
        db.delete(w)
        db.commit()
    return {"ok": True}


@router.get("/notifications")
def notifications(user: User = Depends(get_current_user)):
    return get_inapp_notifications(user.id)
