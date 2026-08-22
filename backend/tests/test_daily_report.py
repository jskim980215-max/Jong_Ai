"""일일 리포트 서비스 테스트: 하루 1회 멱등 + 추천/요약 + 강제 재생성."""
from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.ingest import run_collection
from app.models import DailyReport, RecommendationProfile, User
from app.services.daily_report import get_or_create_today


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    s = Session()
    s.add(User(id=1, email="u@example.com", hashed_password="x"))
    s.commit()
    run_collection(s, "mock")
    yield s
    s.close()


def test_creates_once_per_day(db):
    r1 = get_or_create_today(db, 1)
    assert r1.report_date == date.today()
    assert len(r1.items) >= 1                      # 추천 물건 존재(프로필 없으면 상위 점수)
    assert "total_cases" in r1.summary

    r2 = get_or_create_today(db, 1)                # 같은 날 재호출 → 동일 레코드(멱등)
    assert r2.id == r1.id
    assert db.scalar(select(func.count()).select_from(DailyReport)) == 1


def test_force_regenerates_same_row(db):
    r1 = get_or_create_today(db, 1)
    gen1 = r1.generated_at
    r2 = get_or_create_today(db, 1, force=True)
    assert r2.id == r1.id and r2.generated_at >= gen1
    assert db.scalar(select(func.count()).select_from(DailyReport)) == 1


def test_profile_based_recommendation(db):
    db.add(RecommendationProfile(
        user_id=1, sido="대구광역시", property_types=["아파트"], min_failed_bids=1,
    ))
    db.commit()
    r = get_or_create_today(db, 1, force=True)
    assert "프로필" in r.summary["basis"]
    # 대구 아파트만 추천되어야 함
    assert all("대구" in it["region"] for it in r.items)
