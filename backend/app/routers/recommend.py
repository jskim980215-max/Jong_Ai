"""추천 프로필 + 오늘의 추천 + 신규조건충족 알림 트리거."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import RecommendationProfile, User
from ..notifications.service import service
from ..recommend import recommend_for_profile
from ..schemas import RecommendationProfileIn
from ..security import get_current_user

router = APIRouter(prefix="/api/recommend", tags=["recommend"])


@router.put("/profile")
def upsert_profile(payload: RecommendationProfileIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    profile = db.scalar(select(RecommendationProfile).where(RecommendationProfile.user_id == user.id))
    if profile is None:
        profile = RecommendationProfile(user_id=user.id)
        db.add(profile)
    for k, v in payload.model_dump().items():
        setattr(profile, k, v)
    db.commit()
    return {"ok": True}


@router.get("/today")
def today(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    profile = db.scalar(select(RecommendationProfile).where(RecommendationProfile.user_id == user.id))
    if profile is None:
        raise HTTPException(400, "먼저 추천 프로필을 설정하세요 (PUT /api/recommend/profile)")
    items = recommend_for_profile(db, profile)
    return {"count": len(items), "items": items}


@router.post("/scan")
def scan_and_notify(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """조건 충족 물건을 찾아 알림 발송(신규 물건 발생 알림의 수동 트리거)."""
    profile = db.scalar(select(RecommendationProfile).where(RecommendationProfile.user_id == user.id))
    if profile is None:
        raise HTTPException(400, "추천 프로필을 먼저 설정하세요")
    items = recommend_for_profile(db, profile)
    if items and profile.alert_enabled:
        top = items[0]
        service.notify(
            user_id=user.id,
            title=f"조건에 맞는 추천 경매 {len(items)}건",
            body=f"최상위: {top['case_number']} · {top['region']} · 투자점수 {top['investment_score']}",
            meta={"count": len(items)},
        )
    return {"notified": bool(items and profile.alert_enabled), "count": len(items)}
