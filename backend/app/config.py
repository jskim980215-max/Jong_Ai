"""애플리케이션 설정. 환경변수(.env) 기반."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # 미설정 시 로컬 SQLite 파일로 폴백 (운영은 PostgreSQL 권장)
    database_url: str = ""
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 1440
    # 활성 데이터 Provider: mock | court | aggregator | csv (기본 mock)
    auction_data_provider: str = "mock"
    default_collector: str = "sample"  # (하위호환) 구 collector 이름
    notify_email_from: str = "noreply@example.com"

    # 외부 Provider 설정 (프론트에 노출 금지 · .env 로만 주입)
    aggregator_base_url: str = ""
    aggregator_api_key: str = ""
    court_provider_base_url: str = ""
    # 법원 경매 Provider 하위선택: official | mock (기본 mock)
    court_auction_provider: str = "mock"
    # 국토교통부 실거래가 API (공공데이터포털 자동승인 서비스)
    molit_api_key: str = ""
    molit_api_base_url: str = "https://apis.data.go.kr/1613000"
    # 구독한 서비스 경로. 기본=아파트 매매 실거래가(기본버전).
    # 상세버전 구독 시: /RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev
    molit_apt_trade_path: str = "/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade"
    # 데모용: 실거래 조회 기준월(YYYYMM). 미설정 시 오늘 기준 최근월.
    # (샘플 물건은 매각기일이 미래라, 실거래가 존재하는 과거월로 시연하기 위함)
    molit_reference_month: str = ""
    # 외부 HTTP 호출 타임아웃/재시도 (실 Provider 공통 정책)
    provider_timeout_seconds: float = 10.0
    provider_max_retries: int = 2

    @property
    def transaction_provider_ready(self) -> bool:
        return bool(self.molit_api_key)

    @property
    def effective_provider(self) -> str:
        """구 default_collector='sample' 을 신 provider='mock' 으로 매핑."""
        name = (self.auction_data_provider or "").strip().lower()
        if name:
            return "mock" if name == "sample" else name
        return "mock" if self.default_collector == "sample" else self.default_collector

    @property
    def effective_database_url(self) -> str:
        url = self.database_url or "sqlite:///./auction_dev.db"
        # Render/Heroku 등이 주는 postgres:// → SQLAlchemy 호환 형식으로 정규화
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
