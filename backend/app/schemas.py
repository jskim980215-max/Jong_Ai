"""Pydantic 입출력 스키마."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class PropertyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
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


class TenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    tenant_name: str | None = None
    deposit: int | None = None
    monthly_rent: int | None = None
    fixed_date: date | None = None
    move_in_date: date | None = None
    priority_right: str | None = None
    distribution_right: str | None = None
    verification_status: str = "확인 필요"


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    document_type: str
    document_url: str | None = None
    source: str | None = None


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    estimated_market_price: int | None = None
    estimated_total_cost: int | None = None
    estimated_sale_price: int | None = None
    estimated_profit: int | None = None
    estimated_roi: float | None = None
    risk_score: int | None = None
    investment_score: int | None = None
    analysis_status: str = "예상치"
    breakdown: dict | None = None


class ChangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    field: str
    old_value: str | None = None
    new_value: str | None = None
    changed_at: datetime


class CaseSummary(BaseModel):
    """목록/카드용 요약."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    case_number: str
    court_name: str | None = None
    item_number: str
    property_type: str | None = None
    address: str | None = None
    sido: str | None = None
    sigungu: str | None = None
    appraisal_price: int | None = None
    minimum_bid_price: int | None = None
    discount_rate: float | None = None
    bid_date: date | None = None
    failed_bid_count: int = 0
    status: str | None = None
    source: str
    verification_status: str
    investment_score: int | None = None


class CaseDetail(CaseSummary):
    department: str | None = None
    court_code: str | None = None
    case_name: str | None = None
    property_name: str | None = None
    legal_dong_code: str | None = None
    road_address: str | None = None
    jibun: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    bid_deposit: int | None = None
    expected_sale_price: int | None = None
    bid_time: str | None = None
    bid_location: str | None = None
    first_bid_date: date | None = None
    sale_decision_date: date | None = None
    distribution_demand_deadline: date | None = None
    sale_status: str | None = None
    data_version: str | None = None
    collected_at: datetime | None = None
    source_url: str | None = None
    property_: PropertyOut | None = Field(default=None, alias="property_")
    tenants: list[TenantOut] = []
    documents: list[DocumentOut] = []
    analysis: AnalysisOut | None = None
    changes: list[ChangeOut] = []
    rights_checklist: list[dict] | None = None
    ai_summary: dict | None = None
    site_visit_checklist: list[str] | None = None
    bid_estimates: list[dict] | None = None
    provenance: list[dict] | None = None


class ProfitInput(BaseModel):
    """수익성 계산 입력 (사용자가 직접 입력 가능)."""
    purchase_price: int | None = Field(None, description="매입가격(미입력 시 최저매각가격 사용)")
    acquisition_tax: int | None = None
    legal_cost: int | None = None
    eviction_cost: int | None = None
    repair_cost: int | None = None
    other_cost: int | None = None
    estimated_sale_price: int | None = None


class ManualAuctionIn(BaseModel):
    """법원사이트에서 확인한 물건을 직접 입력(관리자). 모르는 값은 비워두면 '확인 필요'."""
    case_number: str
    court_name: str
    item_number: str = "1"
    department: str | None = None
    case_name: str | None = None
    property_type: str | None = None       # 아파트/오피스텔/빌라/토지 ...
    property_name: str | None = None       # 예: 범어롯데캐슬
    address: str | None = None
    sido: str | None = None
    sigungu: str | None = None
    eupmyeondong: str | None = None
    legal_dong_code: str | None = None     # 실거래가 자동연결에 사용(앞5자리)
    appraisal_price: int | None = None
    minimum_bid_price: int | None = None
    bid_deposit: int | None = None
    bid_date: str | None = None            # YYYY-MM-DD
    first_bid_date: str | None = None
    sale_decision_date: str | None = None
    distribution_demand_deadline: str | None = None
    failed_bid_count: int | None = None
    status: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    source_url: str | None = None
    special_conditions: list[str] | None = None
    property: dict | None = None           # {exclusive_area, floor, ...} 선택
    tenants: list[dict] | None = None


class TransactionBulkIn(BaseModel):
    """GAS 등 수집기가 보내는 실거래 배치. 표준 Transaction dict 목록."""
    source: str = "MOLIT_GAS"
    kind: str = "molit_apt_trade"
    note: str | None = None
    items: list[dict]


class WatchlistIn(BaseModel):
    auction_case_id: int
    memo: str | None = None
    alert_enabled: bool = True


class RecommendationProfileIn(BaseModel):
    sido: str | None = None
    sigungu: str | None = None
    property_types: list[str] | None = None
    max_investment: int | None = None
    min_discount_rate: float | None = None
    min_roi: float | None = None
    min_failed_bids: int | None = None
    min_exclusive_area: float | None = None
    max_exclusive_area: float | None = None
    alert_enabled: bool = True
