"""Provider 계층 전용 예외 (내부용).

라우터/서비스는 이 예외를 잡아 사용자에게는 안전한 메시지만 노출한다.
(stack trace·내부 상세를 그대로 노출하지 않는다.)
"""
from __future__ import annotations


class ProviderError(Exception):
    """모든 Provider 예외의 베이스."""

    #: 안정적인 기계식 코드 (CollectionLog.error_code, 사용자 메시지 매핑에 사용)
    code: str = "PROVIDER_ERROR"
    #: 사용자에게 보여줄 안전한 메시지(내부 상세 미포함)
    user_message: str = "데이터를 가져오는 중 문제가 발생했습니다. 잠시 후 다시 시도해주세요."

    def __init__(self, message: str | None = None, *, provider: str | None = None):
        self.provider = provider
        super().__init__(message or self.user_message)


class ProviderTimeoutError(ProviderError):
    code = "PROVIDER_TIMEOUT"
    user_message = "데이터 제공처 응답이 지연되고 있습니다. 잠시 후 다시 시도해주세요."


class ProviderAuthenticationError(ProviderError):
    code = "PROVIDER_AUTH"
    user_message = "데이터 제공처 인증에 실패했습니다. 관리자에게 문의해주세요."


class ProviderRateLimitError(ProviderError):
    code = "PROVIDER_RATE_LIMIT"
    user_message = "요청이 많아 잠시 제한되었습니다. 잠시 후 다시 시도해주세요."


class InvalidAuctionDataError(ProviderError):
    """외부 데이터가 표준 모델 규칙(필수필드/가격/날짜)을 위반."""

    code = "INVALID_AUCTION_DATA"
    user_message = "일부 경매 데이터가 올바르지 않아 처리하지 못했습니다."


class ProviderNotImplementedError(ProviderError):
    """공식 접근수단/계약이 확정되지 않아 아직 구현할 수 없는 Provider."""

    code = "PROVIDER_NOT_IMPLEMENTED"
    user_message = "해당 데이터 제공처는 아직 연결되지 않았습니다."


class ProviderConfigError(ProviderError):
    """필수 설정(BASE_URL/API_KEY 등) 누락."""

    code = "PROVIDER_CONFIG"
    user_message = "데이터 제공처 설정이 완료되지 않았습니다. 관리자에게 문의해주세요."
