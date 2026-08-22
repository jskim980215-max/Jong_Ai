"""ORM 모델 = 확정 DB 스키마 (STEP 4).

유니크 키: (source, case_number, item_number) — 동일 사건/물건 중복 저장 방지.
가격은 원 단위 정수(BigInteger), 면적은 ㎡(Numeric).
출처(source)/검증상태(verification_status)를 데이터에 항상 라벨링한다.
"""
from __future__ import annotations

from datetime import datetime, date

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AuctionCase(Base):
    __tablename__ = "auction_cases"
    # 물건 식별자: 법원 + 사건번호 + 물건번호 (Provider 변경돼도 동일물건 중복 방지)
    __table_args__ = (
        UniqueConstraint("court_name", "case_number", "item_number", name="uq_court_case_item"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    # 출처/검증 라벨 — 데이터 신뢰도의 근거
    source: Mapped[str] = mapped_column(String(32), default="SAMPLE", index=True)
    source_url: Mapped[str | None] = mapped_column(String(512))
    verification_status: Mapped[str] = mapped_column(String(32), default="확인 필요")

    # 기본정보
    case_number: Mapped[str] = mapped_column(String(64), index=True)   # 예: 2026타경12345
    court_name: Mapped[str | None] = mapped_column(String(64), index=True)
    department: Mapped[str | None] = mapped_column(String(64))          # 담당계
    item_number: Mapped[str] = mapped_column(String(16), default="1")   # 물건번호
    court_code: Mapped[str | None] = mapped_column(String(16), index=True)  # 법원코드
    case_name: Mapped[str | None] = mapped_column(String(256))          # 사건명
    property_type: Mapped[str | None] = mapped_column(String(32), index=True)  # 물건종류
    property_name: Mapped[str | None] = mapped_column(String(256))      # 물건명
    legal_dong_code: Mapped[str | None] = mapped_column(String(16), index=True)  # 법정동코드(실거래 연계)

    # 주소
    address: Mapped[str | None] = mapped_column(String(512), index=True)
    sido: Mapped[str | None] = mapped_column(String(32), index=True)    # 시/도
    sigungu: Mapped[str | None] = mapped_column(String(64), index=True) # 시/군/구
    eupmyeondong: Mapped[str | None] = mapped_column(String(64), index=True)
    road_address: Mapped[str | None] = mapped_column(String(512))
    jibun: Mapped[str | None] = mapped_column(String(128))
    # 지오코딩 결과(지도/실거래가 확장용). 공식데이터에 없으면 None 유지.
    latitude: Mapped[float | None] = mapped_column(Numeric(10, 7))
    longitude: Mapped[float | None] = mapped_column(Numeric(10, 7))

    # 가격 (원 단위)
    appraisal_price: Mapped[int | None] = mapped_column(BigInteger)     # 감정평가액
    minimum_bid_price: Mapped[int | None] = mapped_column(BigInteger)   # 최저매각가격
    bid_deposit: Mapped[int | None] = mapped_column(BigInteger)         # 입찰보증금

    expected_sale_price: Mapped[int | None] = mapped_column(BigInteger)  # 예상 낙찰가(확보 시)

    # 일정/상태
    bid_date: Mapped[date | None] = mapped_column(Date, index=True)     # 매각기일(현재)
    first_bid_date: Mapped[date | None] = mapped_column(Date)           # 최초매각기일
    sale_decision_date: Mapped[date | None] = mapped_column(Date)       # 매각결정기일
    bid_time: Mapped[str | None] = mapped_column(String(16))
    bid_location: Mapped[str | None] = mapped_column(String(128))       # 입찰장소
    distribution_demand_deadline: Mapped[date | None] = mapped_column(Date)  # 배당요구종기
    failed_bid_count: Mapped[int] = mapped_column(Integer, default=0)   # 유찰횟수
    status: Mapped[str | None] = mapped_column(String(32), index=True)  # 진행상태(경매상태)
    sale_status: Mapped[str | None] = mapped_column(String(32))         # 매각상태
    special_conditions: Mapped[list | None] = mapped_column(JSON)       # 특별매각조건/특이사항

    # 출처/버전 메타
    data_version: Mapped[str | None] = mapped_column(String(32))
    collected_at: Mapped[datetime | None] = mapped_column(DateTime)     # Provider가 수집한 시각
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    property_: Mapped["Property"] = relationship(
        back_populates="case", uselist=False, cascade="all, delete-orphan"
    )
    tenants: Mapped[list["Tenant"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    documents: Mapped[list["Document"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    analysis: Mapped["Analysis"] = relationship(
        back_populates="case", uselist=False, cascade="all, delete-orphan"
    )
    changes: Mapped[list["CaseChangeHistory"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )

    @property
    def discount_rate(self) -> float | None:
        """할인율(%) = 최저매각가격 / 감정가 × 100. 없으면 None."""
        if self.appraisal_price and self.minimum_bid_price:
            return round(self.minimum_bid_price / self.appraisal_price * 100, 1)
        return None


class Property(Base):
    __tablename__ = "properties"

    id: Mapped[int] = mapped_column(primary_key=True)
    auction_case_id: Mapped[int] = mapped_column(
        ForeignKey("auction_cases.id", ondelete="CASCADE"), unique=True
    )
    land_area: Mapped[float | None] = mapped_column(Numeric(12, 2))       # 토지면적 ㎡
    building_area: Mapped[float | None] = mapped_column(Numeric(12, 2))   # 건물면적 ㎡
    exclusive_area: Mapped[float | None] = mapped_column(Numeric(12, 2))  # 전용면적 ㎡
    floor: Mapped[str | None] = mapped_column(String(16))                 # 해당층
    total_floor: Mapped[str | None] = mapped_column(String(16))           # 총층수
    structure: Mapped[str | None] = mapped_column(String(64))             # 구조
    approval_date: Mapped[date | None] = mapped_column(Date)              # 사용승인일
    parking: Mapped[str | None] = mapped_column(String(64))
    usage: Mapped[str | None] = mapped_column(String(64))                 # 용도
    direction: Mapped[str | None] = mapped_column(String(16))             # 방향

    case: Mapped[AuctionCase] = relationship(back_populates="property_")


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(primary_key=True)
    auction_case_id: Mapped[int] = mapped_column(
        ForeignKey("auction_cases.id", ondelete="CASCADE"), index=True
    )
    tenant_name: Mapped[str | None] = mapped_column(String(64))   # 개인정보 최소화 → 마스킹 저장
    lease_date: Mapped[date | None] = mapped_column(Date)
    deposit: Mapped[int | None] = mapped_column(BigInteger)       # 보증금
    monthly_rent: Mapped[int | None] = mapped_column(BigInteger)
    fixed_date: Mapped[date | None] = mapped_column(Date)         # 확정일자
    move_in_date: Mapped[date | None] = mapped_column(Date)       # 전입일
    priority_right: Mapped[str | None] = mapped_column(String(32))     # 대항력 (확인필요 가능)
    distribution_right: Mapped[str | None] = mapped_column(String(32)) # 우선변제권
    source: Mapped[str | None] = mapped_column(String(64))
    verification_status: Mapped[str] = mapped_column(String(32), default="확인 필요")

    case: Mapped[AuctionCase] = relationship(back_populates="tenants")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    auction_case_id: Mapped[int] = mapped_column(
        ForeignKey("auction_cases.id", ondelete="CASCADE"), index=True
    )
    document_type: Mapped[str] = mapped_column(String(32))  # 매각물건명세서/현황조사서/감정평가서 ...
    document_url: Mapped[str | None] = mapped_column(String(512))
    document_hash: Mapped[str | None] = mapped_column(String(64))
    extracted_text: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    case: Mapped[AuctionCase] = relationship(back_populates="documents")


class Analysis(Base):
    __tablename__ = "analysis"

    id: Mapped[int] = mapped_column(primary_key=True)
    auction_case_id: Mapped[int] = mapped_column(
        ForeignKey("auction_cases.id", ondelete="CASCADE"), unique=True
    )
    estimated_market_price: Mapped[int | None] = mapped_column(BigInteger)
    estimated_acquisition_cost: Mapped[int | None] = mapped_column(BigInteger)
    estimated_tax: Mapped[int | None] = mapped_column(BigInteger)
    estimated_repair_cost: Mapped[int | None] = mapped_column(BigInteger)
    estimated_total_cost: Mapped[int | None] = mapped_column(BigInteger)
    estimated_sale_price: Mapped[int | None] = mapped_column(BigInteger)
    estimated_profit: Mapped[int | None] = mapped_column(BigInteger)
    estimated_roi: Mapped[float | None] = mapped_column(Numeric(6, 2))
    risk_score: Mapped[int | None] = mapped_column(Integer)         # 0~15 (위험 반영, 낮을수록 위험)
    investment_score: Mapped[int | None] = mapped_column(Integer)   # 0~100
    analysis_status: Mapped[str] = mapped_column(String(32), default="예상치")
    # 근거/계산식 표시용 (요구사항: 모든 분석에 근거 표시)
    breakdown: Mapped[dict | None] = mapped_column(JSON)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    case: Mapped[AuctionCase] = relationship(back_populates="analysis")


class CaseChangeHistory(Base):
    """최저가/기일/상태/유찰/매각결과 변경 이력 (STEP 19)."""

    __tablename__ = "case_change_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    auction_case_id: Mapped[int] = mapped_column(
        ForeignKey("auction_cases.id", ondelete="CASCADE"), index=True
    )
    field: Mapped[str] = mapped_column(String(64))   # minimum_bid_price / bid_date / status ...
    old_value: Mapped[str | None] = mapped_column(String(256))
    new_value: Mapped[str | None] = mapped_column(String(256))
    changed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    case: Mapped[AuctionCase] = relationship(back_populates="changes")


class Watchlist(Base):
    __tablename__ = "watchlist"
    __table_args__ = (UniqueConstraint("user_id", "auction_case_id", name="uq_user_case"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    auction_case_id: Mapped[int] = mapped_column(
        ForeignKey("auction_cases.id", ondelete="CASCADE"), index=True
    )
    memo: Mapped[str | None] = mapped_column(Text)
    alert_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class CollectionLog(Base):
    """수집 실행 로그 (STEP 20 관리자 페이지)."""

    __tablename__ = "collection_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(32), default="mock")  # 활성 Provider
    collector: Mapped[str] = mapped_column(String(32))                 # (하위호환) provider와 동일값
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())  # requestTime
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)     # responseTime
    fetched_count: Mapped[int] = mapped_column(Integer, default=0)     # itemCount
    created_count: Mapped[int] = mapped_column(Integer, default=0)
    updated_count: Mapped[int] = mapped_column(Integer, default=0)
    changed_count: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    error_code: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="running")  # running/success/failed
    message: Mapped[str | None] = mapped_column(Text)                   # errorMessage

    @property
    def duration_ms(self) -> int | None:
        if self.finished_at and self.started_at:
            return int((self.finished_at - self.started_at).total_seconds() * 1000)
        return None


class RecommendationProfile(Base):
    """사용자 투자조건 (STEP 11 자동추천)."""

    __tablename__ = "recommendation_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    sido: Mapped[str | None] = mapped_column(String(32))
    sigungu: Mapped[str | None] = mapped_column(String(64))
    property_types: Mapped[list | None] = mapped_column(JSON)
    max_investment: Mapped[int | None] = mapped_column(BigInteger)
    min_discount_rate: Mapped[float | None] = mapped_column(Numeric(5, 2))  # 최소 할인율(감정가-최저가)
    min_roi: Mapped[float | None] = mapped_column(Numeric(6, 2))
    min_failed_bids: Mapped[int | None] = mapped_column(Integer)
    min_exclusive_area: Mapped[float | None] = mapped_column(Numeric(12, 2))
    max_exclusive_area: Mapped[float | None] = mapped_column(Numeric(12, 2))
    alert_enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class AnalysisProvenance(Base):
    """분석값 근거 추적(provenance). 어떤 값이 어떤 원본·계산식에서 나왔는지."""

    __tablename__ = "analysis_provenance"

    id: Mapped[int] = mapped_column(primary_key=True)
    auction_case_id: Mapped[int] = mapped_column(
        ForeignKey("auction_cases.id", ondelete="CASCADE"), index=True
    )
    field: Mapped[str] = mapped_column(String(64))        # 예: investment_score, estimated_roi
    value: Mapped[str | None] = mapped_column(String(128))
    formula: Mapped[str | None] = mapped_column(String(256))
    inputs: Mapped[list | None] = mapped_column(JSON)     # [{src, ids}] 근거 원본
    computed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class BidEstimate(Base):
    """예상 낙찰가 시나리오(보수/기준/공격). 하나의 숫자로 단정하지 않는다."""

    __tablename__ = "bid_estimates"

    id: Mapped[int] = mapped_column(primary_key=True)
    auction_case_id: Mapped[int] = mapped_column(
        ForeignKey("auction_cases.id", ondelete="CASCADE"), index=True
    )
    scenario: Mapped[str] = mapped_column(String(16))     # conservative / base / aggressive
    estimated_price: Mapped[int | None] = mapped_column(BigInteger)
    rate_vs_appraisal: Mapped[float | None] = mapped_column(Numeric(6, 2))  # 감정가 대비 %
    basis: Mapped[str | None] = mapped_column(String(256))
    computed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class RawIngest(Base):
    """수집 원본 스냅샷 (provenance 시작점). 어떤 소스가 언제 무엇을 보냈는지 보관."""

    __tablename__ = "raw_ingests"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(64), index=True)   # 예: MOLIT_GAS
    kind: Mapped[str] = mapped_column(String(64))                 # 예: molit_apt_trade
    item_count: Mapped[int] = mapped_column(Integer, default=0)
    payload: Mapped[dict | None] = mapped_column(JSON)           # 원본(정제 전) 스냅샷/요약
    note: Mapped[str | None] = mapped_column(Text)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class MarketTransaction(Base):
    """국토부 실거래 캐시. 매 요청마다 외부 API 호출하지 않도록 저장.

    dedup_key(거래 고유 조합)로 중복 방지. 출처·기준일을 항상 라벨링.
    """

    __tablename__ = "market_transactions"
    __table_args__ = (UniqueConstraint("dedup_key", name="uq_market_tx_dedup"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dedup_key: Mapped[str] = mapped_column(String(200), index=True)
    sigungu: Mapped[str | None] = mapped_column(String(32))        # 지역코드(5자리 등)
    legal_dong_code: Mapped[str | None] = mapped_column(String(16), index=True)
    legal_dong: Mapped[str | None] = mapped_column(String(64), index=True)  # 읍면동명
    road_name: Mapped[str | None] = mapped_column(String(128))
    building_name: Mapped[str | None] = mapped_column(String(128), index=True)
    building_number: Mapped[str | None] = mapped_column(String(64))
    address: Mapped[str | None] = mapped_column(String(256))
    property_type: Mapped[str | None] = mapped_column(String(32))
    exclusive_area: Mapped[float | None] = mapped_column(Numeric(12, 4))
    floor: Mapped[str | None] = mapped_column(String(16))
    build_year: Mapped[int | None] = mapped_column(Integer)
    deal_price: Mapped[int | None] = mapped_column(BigInteger)     # 원
    deal_date: Mapped[date | None] = mapped_column(Date, index=True)
    deal_type: Mapped[str | None] = mapped_column(String(32))
    canceled: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(32), default="MOLIT")
    source_url: Mapped[str | None] = mapped_column(String(256))
    collected_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class DailyReport(Base):
    """일일 리포트 스냅샷 (하루 1회, 사용자별). '오늘의 추천 경매' 저장·재열람용."""

    __tablename__ = "daily_reports"
    __table_args__ = (
        UniqueConstraint("user_id", "report_date", name="uq_user_report_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    report_date: Mapped[date] = mapped_column(Date, index=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    summary: Mapped[dict | None] = mapped_column(JSON)   # 요약 카운트/지표
    items: Mapped[list | None] = mapped_column(JSON)     # 오늘의 추천 물건 목록
