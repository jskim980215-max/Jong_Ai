"""일일 리포트 서비스 — '오늘의 추천 경매' 스냅샷.

- 하루 1회(사용자별) 생성: (user_id, report_date) 유니크로 멱등.
- 프로필이 있으면 조건 기반 추천, 없으면 투자점수 상위로 대체.
- 신규/변경 물건 요약과 일정 카운트 포함.
- scheduler(예: 매일 새벽)에서 generate_for_user 를 호출하도록 서비스 계층으로 분리.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..analysis.engine import compute_discount_rate
from ..models import AuctionCase, CaseChangeHistory, DailyReport, RecommendationProfile
from ..recommend import recommend_for_profile


def _summary(db: Session, since: datetime) -> dict:
    today = date.today()
    total = db.scalar(select(func.count()).select_from(AuctionCase)) or 0
    today_bid = db.scalar(
        select(func.count()).select_from(AuctionCase).where(AuctionCase.bid_date == today)
    ) or 0
    this_week = db.scalar(
        select(func.count()).select_from(AuctionCase).where(
            AuctionCase.bid_date >= today, AuctionCase.bid_date <= today + timedelta(days=7)
        )
    ) or 0
    new_count = db.scalar(
        select(func.count()).select_from(AuctionCase).where(AuctionCase.first_seen_at >= since)
    ) or 0
    changed_count = db.scalar(
        select(func.count(func.distinct(CaseChangeHistory.auction_case_id)))
        .where(CaseChangeHistory.changed_at >= since)
    ) or 0
    return {
        "total_cases": total,
        "today_bid": today_bid,
        "this_week_bid": this_week,
        "new_since_yesterday": new_count,
        "changed_since_yesterday": changed_count,
    }


def _fallback_top(db: Session, limit: int) -> list[dict]:
    """프로필 미설정 시: 투자점수 상위 물건."""
    cases = db.scalars(
        select(AuctionCase).join(AuctionCase.analysis).limit(200)
    ).all()
    cases = [c for c in cases if c.analysis]
    cases.sort(key=lambda c: c.analysis.investment_score or 0, reverse=True)
    out = []
    for c in cases[:limit]:
        out.append({
            "case_id": c.id, "case_number": c.case_number,
            "property_type": c.property_type,
            "region": f"{c.sido or ''} {c.sigungu or ''}".strip(),
            "appraisal_price": c.appraisal_price, "minimum_bid_price": c.minimum_bid_price,
            "discount_rate": compute_discount_rate(c),
            "bid_date": c.bid_date.isoformat() if c.bid_date else None,
            "estimated_roi": float(c.analysis.estimated_roi) if c.analysis.estimated_roi is not None else None,
            "investment_score": c.analysis.investment_score,
            "risk_score": c.analysis.risk_score,
        })
    return out


def build_report_payload(db: Session, user_id: int, *, limit: int = 10) -> dict:
    since = datetime.utcnow() - timedelta(days=1)
    profile = db.scalar(
        select(RecommendationProfile).where(RecommendationProfile.user_id == user_id)
    )
    if profile:
        items = recommend_for_profile(db, profile, limit=limit)
        basis = "프로필 조건 기반 추천"
    else:
        items = _fallback_top(db, limit)
        basis = "프로필 미설정 → 투자점수 상위 (프로필 설정 시 맞춤 추천)"

    return {
        "basis": basis,
        "summary": _summary(db, since),
        "items": items,
        "disclaimer": "샘플/참고용 추천이며 투자수익을 보장하지 않습니다. 권리·시세는 직접 확인하세요.",
    }


def get_or_create_today(db: Session, user_id: int, *, force: bool = False) -> DailyReport:
    """오늘자 리포트 조회, 없으면 생성(하루 1회). force=True 면 재생성."""
    today = date.today()
    report = db.scalar(
        select(DailyReport).where(
            DailyReport.user_id == user_id, DailyReport.report_date == today
        )
    )
    if report and not force:
        return report

    payload = build_report_payload(db, user_id)
    if report is None:
        report = DailyReport(user_id=user_id, report_date=today)
        db.add(report)
    report.generated_at = datetime.utcnow()
    report.summary = payload["summary"]
    report.items = payload["items"]
    # basis/disclaimer 는 summary 에 병합해 보관
    report.summary = {**payload["summary"], "basis": payload["basis"], "disclaimer": payload["disclaimer"]}
    db.commit()
    db.refresh(report)
    return report


def generate_for_all_users(db: Session) -> int:
    """scheduler 용: 모든 사용자에 대해 오늘자 리포트 생성. 생성 건수 반환."""
    from ..models import User

    user_ids = db.scalars(select(User.id)).all()
    for uid in user_ids:
        get_or_create_today(db, uid, force=True)
    return len(user_ids)
