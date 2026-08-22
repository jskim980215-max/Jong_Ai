"""표준 경매 데이터 모델(DTO) + Provider 인터페이스.

핵심: 애플리케이션 전체는 이 표준 DTO만 사용한다. 외부 Provider의 필드명/형식이
무엇이든 각 Provider가 자기 응답을 이 DTO로 정규화(Parser→Normalizer)해서 반환한다.
DB·서비스·라우터는 특정 Provider를 알 필요가 없다.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ─────────────────────────── 검색 파라미터 ───────────────────────────
class AuctionSearchParams(BaseModel):
    """Provider 검색 파라미터(표준). Provider가 자기 API 파라미터로 변환한다."""

    model_config = ConfigDict(extra="forbid")

    sido: str | None = None
    sigungu: str | None = None
    eupmyeondong: str | None = None
    court_name: str | None = None
    property_types: list[str] | None = None
    keyword: str | None = None
    appraisal_min: int | None = None
    appraisal_max: int | None = None
    min_bid_min: int | None = None
    min_bid_max: int | None = None
    min_failed_bids: int | None = None
    bid_date_from: date | None = None
    bid_date_to: date | None = None
    limit: int = Field(default=200, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)


# ─────────────────────────── 표준 DTO ───────────────────────────
class NormalizedProperty(BaseModel):
    land_area: float | None = None
    building_area: float | None = None
    exclusive_area: float | None = None
    floor: str | None = None
    total_floor: str | None = None
    structure: str | None = None
    approval_date: date | None = None
    parking: str | None = None
    usage: str | None = None
    direction: str | None = None


class NormalizedTenant(BaseModel):
    tenant_name: str | None = None       # 개인정보 최소화 · 마스킹 저장
    deposit: int | None = None
    monthly_rent: int | None = None
    lease_date: date | None = None
    fixed_date: date | None = None       # 확정일자
    move_in_date: date | None = None     # 전입일
    priority_right: str | None = "확인 필요"   # 대항력 (자동 확정 금지)
    distribution_right: str | None = "확인 필요"
    source: str | None = None
    verification_status: str = "확인 필요"


class NormalizedDocument(BaseModel):
    document_type: str                   # 매각물건명세서/현황조사서/감정평가서 ...
    document_url: str | None = None
    source: str | None = None


class NormalizedAuction(BaseModel):
    """표준 경매물건. 모든 Provider의 공통 출력 형식."""

    # 식별
    case_number: str
    item_number: str = "1"
    court_name: str | None = None
    court_code: str | None = None
    case_name: str | None = None
    department: str | None = None
    property_type: str | None = None
    property_name: str | None = None
    legal_dong_code: str | None = None

    # 주소/좌표
    address: str | None = None
    sido: str | None = None
    sigungu: str | None = None
    eupmyeondong: str | None = None
    road_address: str | None = None
    jibun: str | None = None
    latitude: float | None = None
    longitude: float | None = None

    # 가격(원 단위)
    appraisal_price: int | None = None
    minimum_bid_price: int | None = None
    bid_deposit: int | None = None
    expected_sale_price: int | None = None

    # 일정/상태
    bid_date: date | None = None
    first_bid_date: date | None = None
    sale_decision_date: date | None = None
    bid_time: str | None = None
    bid_location: str | None = None
    distribution_demand_deadline: date | None = None
    failed_bid_count: int = 0
    status: str | None = None
    sale_status: str | None = None
    special_conditions: list[str] = Field(default_factory=list)

    # 하위 정보
    property_: NormalizedProperty | None = None
    tenants: list[NormalizedTenant] = Field(default_factory=list)
    documents: list[NormalizedDocument] = Field(default_factory=list)

    # 출처 메타 (요구사항: 모든 외부 데이터에 출처·기준일)
    source: str = "UNKNOWN"
    source_url: str | None = None
    verification_status: str = "확인 필요"
    collected_at: datetime | None = None
    data_version: str | None = None

    def to_ingest_dict(self) -> dict[str, Any]:
        """ingest 파이프라인(normalizer 출력과 동일한 구조)으로 변환."""
        d = self.model_dump()
        case = {k: d[k] for k in (
            "source", "source_url", "verification_status", "case_number", "court_name",
            "court_code", "case_name", "department", "item_number", "property_type",
            "property_name", "legal_dong_code", "address",
            "sido", "sigungu", "eupmyeondong", "road_address", "jibun", "latitude",
            "longitude", "appraisal_price", "minimum_bid_price", "bid_deposit",
            "expected_sale_price", "bid_date", "first_bid_date", "sale_decision_date",
            "bid_time", "bid_location", "distribution_demand_deadline", "failed_bid_count",
            "status", "sale_status", "special_conditions", "data_version", "collected_at",
        )}
        return {
            "case": case,
            "property": d["property_"],
            "tenants": d["tenants"],
            "documents": d["documents"],
            "special_conditions": d["special_conditions"],
        }

    def identity(self) -> tuple[str | None, str, str]:
        """중복 식별자: (법원, 사건번호, 물건번호)."""
        return (self.court_name, self.case_number, self.item_number)


# ─────────────────────────── Provider 인터페이스 ───────────────────────────
class AuctionDataProvider(ABC):
    """경매 데이터 공급자 인터페이스. 구현체는 자기 응답을 표준 DTO로 정규화한다."""

    #: 출처 라벨 (DB source 컬럼에 저장)
    name: str = "UNKNOWN"
    #: 이 Provider가 산출하는 데이터의 신뢰 라벨
    verification_status: str = "확인 필요"

    @abstractmethod
    def search_auctions(self, params: AuctionSearchParams) -> list[NormalizedAuction]:
        """조건에 맞는 경매물건 목록(표준 DTO)."""
        raise NotImplementedError

    @abstractmethod
    def get_auction(self, identity: str) -> NormalizedAuction | None:
        """단건 조회. identity 형식은 Provider가 정의(예: '법원|사건번호|물건번호')."""
        raise NotImplementedError

    @abstractmethod
    def get_auction_documents(self, identity: str) -> list[NormalizedDocument]:
        """물건 관련 법원 문서 목록(존재/URL). 원문 자동해석은 별도."""
        raise NotImplementedError
