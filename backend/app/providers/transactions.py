"""실거래가 / 지오코딩 Provider 인터페이스 (지도·시세 확장용 골격).

이번 단계 목표는 '붙일 수 있는 구조'를 만드는 것. 실제 API 연동은 별도 단계.
특정 API(국토부 실거래가, 카카오/네이버 지도 등)에 강결합하지 않도록 인터페이스로 분리한다.

확장 흐름:
  Auction → Normalized Address → Geocoding → (lat,lng) → Nearby Transactions → Market Analysis
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from pydantic import BaseModel, Field


class TransactionSearchParams(BaseModel):
    sido: str | None = None
    sigungu: str | None = None
    eupmyeondong: str | None = None
    property_type: str | None = None
    exclusive_area_min: float | None = None
    exclusive_area_max: float | None = None
    date_from: date | None = None
    date_to: date | None = None
    latitude: float | None = None
    longitude: float | None = None
    radius_m: int | None = None


class Transaction(BaseModel):
    """표준 실거래 레코드."""

    address: str | None = None
    property_type: str | None = None
    exclusive_area: float | None = None
    floor: str | None = None
    deal_price: int | None = None           # 거래금액(원)
    deal_date: date | None = None
    source: str = "UNKNOWN"
    source_url: str | None = None


class GeoPoint(BaseModel):
    latitude: float
    longitude: float
    source: str = "UNKNOWN"
    matched_address: str | None = None


class TransactionDataProvider(ABC):
    name: str = "UNKNOWN"

    @abstractmethod
    def get_transactions(self, params: TransactionSearchParams) -> list[Transaction]:
        raise NotImplementedError


class GeocodingProvider(ABC):
    name: str = "UNKNOWN"

    @abstractmethod
    def geocode(self, address: str) -> GeoPoint | None:
        raise NotImplementedError


# ─────────────────────────── Mock 구현 (개발용) ───────────────────────────
class MockTransactionProvider(TransactionDataProvider):
    """개발용. 실거래 데이터를 임의 생성하지 않는다 → 빈 목록 + 안내."""

    name = "MOCK"

    def get_transactions(self, params: TransactionSearchParams) -> list[Transaction]:
        # 확인된 실거래 데이터가 없으므로 임의 생성하지 않음(원칙 준수).
        return []


class MockGeocodingProvider(GeocodingProvider):
    """개발용. 좌표를 임의 생성하지 않는다 → None 반환."""

    name = "MOCK"

    def geocode(self, address: str) -> GeoPoint | None:
        return None


# ─────────────────────────── 실 구현 골격 (미구현) ───────────────────────────
# TODO(IMPLEMENTATION REQUIRED / API KEY REQUIRED / LEGAL/TERMS REVIEW REQUIRED):
#   MolitTransactionProvider — 국토교통부 실거래가 공개 API 연동.
#     · data.go.kr 서비스키 필요(AGGREGATOR/MOLIT API KEY REQUIRED)
#     · 이용약관/데이터 이용범위 확인(LEGAL/TERMS REVIEW REQUIRED)
#   KakaoGeocodingProvider / NaverGeocodingProvider — 지도 지오코딩 연동.
#     · API 키·이용약관·과금정책 확인(API KEY REQUIRED / LEGAL/TERMS REVIEW REQUIRED)
#     · 키는 backend 환경변수로만 주입, 프론트 노출 금지
