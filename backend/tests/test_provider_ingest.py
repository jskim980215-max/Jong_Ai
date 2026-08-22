"""통합 테스트: Provider → Normalizer → Repository → DB + 실패 케이스.

run_collection 내부의 get_provider 를 페이크로 교체(monkeypatch)해
Provider 계약(정상/중복/변경/각종 오류)이 파이프라인에 올바로 반영되는지 검증한다.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.ingest as ingest_mod
from app.database import Base
from app.ingest import run_collection
from app.models import AuctionCase, CaseChangeHistory
from app.providers import (
    AuctionSearchParams,
    NormalizedAuction,
    ProviderAuthenticationError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    s = Session()
    yield s
    s.close()


class FakeProvider:
    """테스트용 Provider. 지정한 아이템/예외를 그대로 낸다."""

    name = "FAKE"
    verification_status = "테스트"

    def __init__(self, items=None, error=None):
        self._items = items or []
        self._error = error

    def search_auctions(self, params: AuctionSearchParams):
        if self._error:
            raise self._error
        return self._items


def _auction(**over) -> NormalizedAuction:
    base = dict(
        case_number="2026타경777", item_number="1", court_name="서울중앙지방법원",
        property_type="아파트", address="서울특별시 강남구 역삼동 1",
        sido="서울특별시", sigungu="강남구",
        appraisal_price=500_000_000, minimum_bid_price=400_000_000,
        source="FAKE",
    )
    base.update(over)
    return NormalizedAuction(**base)


def _patch(monkeypatch, provider):
    monkeypatch.setattr(ingest_mod, "get_provider", lambda name=None, **kw: provider)


# ─────────────── 정상 흐름 ───────────────
def test_ingest_success(db, monkeypatch):
    _patch(monkeypatch, FakeProvider(items=[_auction()]))
    log = run_collection(db, "fake")
    assert log.status == "success" and log.success is True
    assert log.provider == "fake"
    assert log.fetched_count == 1 and log.created_count == 1
    assert db.scalar(select(AuctionCase).where(AuctionCase.case_number == "2026타경777")) is not None


# ─────────────── 중복 (Provider 변경돼도 병합) ───────────────
def test_dedup_across_providers(db, monkeypatch):
    # 같은 (법원,사건번호,물건번호) 를 서로 다른 source 로 두 번 수집
    _patch(monkeypatch, FakeProvider(items=[_auction(source="MOCK")]))
    run_collection(db, "mock")
    _patch(monkeypatch, FakeProvider(items=[_auction(source="AGGREGATOR")]))
    run_collection(db, "aggregator")

    rows = db.scalars(select(AuctionCase).where(AuctionCase.case_number == "2026타경777")).all()
    assert len(rows) == 1  # Provider 가 달라도 중복 생성 안 됨


def test_change_history_recorded(db, monkeypatch):
    _patch(monkeypatch, FakeProvider(items=[_auction(minimum_bid_price=400_000_000)]))
    run_collection(db, "fake")
    _patch(monkeypatch, FakeProvider(items=[_auction(minimum_bid_price=320_000_000)]))
    log = run_collection(db, "fake")

    assert log.changed_count == 1
    changes = db.scalars(select(CaseChangeHistory)).all()
    assert any(c.field == "minimum_bid_price" and c.new_value == "320000000" for c in changes)


# ─────────────── 실패 케이스 ───────────────
def test_empty_response(db, monkeypatch):
    _patch(monkeypatch, FakeProvider(items=[]))
    log = run_collection(db, "fake")
    assert log.status == "success" and log.fetched_count == 0


@pytest.mark.parametrize("error, code", [
    (ProviderTimeoutError(), "PROVIDER_TIMEOUT"),
    (ProviderAuthenticationError(), "PROVIDER_AUTH"),
    (ProviderRateLimitError(), "PROVIDER_RATE_LIMIT"),
])
def test_provider_errors_logged(db, monkeypatch, error, code):
    _patch(monkeypatch, FakeProvider(error=error))
    log = run_collection(db, "fake")
    assert log.status == "failed" and log.success is False
    assert log.error_code == code
    assert db.scalar(select(AuctionCase)) is None  # 아무것도 저장되지 않음


def test_court_official_not_implemented_via_pipeline(db):
    # official 모드 CourtProvider → NotImplemented 가 로그에 코드로 남는다
    log = run_collection(db, "court", mode="official")
    assert log.status == "failed"
    assert log.error_code == "PROVIDER_NOT_IMPLEMENTED"


def test_court_mock_via_pipeline(db):
    # mock 모드 → 샘플 5건 저장
    log = run_collection(db, "court", mode="mock")
    assert log.status == "success" and log.created_count == 5


def test_record_level_failure_is_isolated(db, monkeypatch):
    """한 레코드 처리 실패가 전체 수집을 중단시키지 않는다."""
    good = _auction(case_number="2026타경111")
    bad = _auction(case_number="2026타경222")
    _patch(monkeypatch, FakeProvider(items=[good, bad]))

    real_upsert = ingest_mod._upsert_case

    def flaky(db_, result):
        if result["case"]["case_number"] == "2026타경222":
            raise ValueError("simulated bad record")
        return real_upsert(db_, result)

    monkeypatch.setattr(ingest_mod, "_upsert_case", flaky)
    log = run_collection(db, "fake")
    assert log.fetched_count == 2
    assert log.created_count == 1 and log.error_count == 1  # 하나는 저장, 하나는 실패
