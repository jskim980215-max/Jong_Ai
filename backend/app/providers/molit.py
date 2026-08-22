"""MolitTransactionProvider — 국토교통부 아파트 매매 실거래가 공개 API 연동.

공식 소스: 공공데이터포털(data.go.kr) '국토교통부_아파트 매매 실거래가 상세 자료'.
  · 자동승인 서비스(서비스키 발급 후 사용).
  · 엔드포인트: {BASE}/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev
  · 필수 파라미터: serviceKey, LAWD_CD(법정동코드 앞 5자리), DEAL_YMD(YYYYMM)
  · 응답: XML

원칙:
  · 서비스키가 없으면(PENDING_EXTERNAL_APPROVAL) 실제 호출하지 않고 ProviderConfigError.
  · 외부 XML을 그대로 노출하지 않고 내부 Transaction DTO 로 정규화.
  · timeout/HTTP/XML/키오류/rate-limit/빈결과/필드누락을 처리.
  · 거래금액(만원, 콤마) → 원 단위로 변환. 확인 불가 필드는 임의 생성하지 않음(None).

주의: 정확한 응답 필드명은 포털 문서/사용자 구독 버전에 따라 다를 수 있어, 여러 후보
      태그명을 허용하도록 파싱했다(aptNm/offiNm 등). 실 키로 스모크 검증 후 확정 필요.
"""
from __future__ import annotations

from datetime import date
from urllib.parse import unquote
from xml.etree import ElementTree as ET

from ..config import get_settings
from .errors import (
    InvalidAuctionDataError,
    ProviderAuthenticationError,
    ProviderConfigError,
    ProviderError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from .transactions import Transaction, TransactionDataProvider, TransactionSearchParams

# data.go.kr 오류 returnReasonCode → 표준 에러
_AUTH_CODES = {"20", "22", "30", "31"}   # 미등록/차단/키오류/기한만료 계열
_RATE_CODES = {"22"}                     # LIMITED_NUMBER_OF_SERVICE_REQUESTS


class MolitTransactionProvider(TransactionDataProvider):
    name = "MOLIT"

    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        s = get_settings()
        raw_key = api_key if api_key is not None else s.molit_api_key
        # 인코딩(%2B/%2F/%3D 포함) 키가 들어와도 안전: 디코딩해서 httpx가 한 번만 인코딩하게 함
        self._api_key = unquote(raw_key) if raw_key and "%" in raw_key else raw_key
        self.base_url = (base_url or s.molit_api_base_url).rstrip("/")
        self._path = s.molit_apt_trade_path
        self._reference_month = s.molit_reference_month.strip()
        self._timeout = s.provider_timeout_seconds
        self._max_retries = s.provider_max_retries

    @property
    def is_ready(self) -> bool:
        return bool(self._api_key)

    def get_transactions(self, params: TransactionSearchParams) -> list[Transaction]:
        if not self.is_ready:
            # 외부 승인/키 대기 상태 — 서비스 계층이 잡아 graceful 처리
            raise ProviderConfigError(
                "MOLIT_API_KEY 미설정 (PENDING_EXTERNAL_APPROVAL)", provider=self.name
            )
        lawd_cd = _lawd_cd(params)
        if not lawd_cd:
            raise InvalidAuctionDataError("법정동코드(LAWD_CD) 필요", provider=self.name)

        results: list[Transaction] = []
        for ymd in self._months(params):
            xml = self._request(lawd_cd, ymd)
            results.extend(self._parse(xml))
        return _apply_filters(results, params)

    def _months(self, params: TransactionSearchParams, count: int = 3) -> list[str]:
        """조회할 계약년월(YYYYMM) 목록. 참조월(데모) > date_to > 오늘 순으로 기준을 잡는다."""
        from datetime import date as _d

        if self._reference_month and len(self._reference_month) == 6:
            y, m = int(self._reference_month[:4]), int(self._reference_month[4:])
        else:
            end = params.date_to or _d.today()
            y, m = end.year, end.month
        ym: list[str] = []
        for _ in range(count):
            ym.append(f"{y:04d}{m:02d}")
            m -= 1
            if m == 0:
                m, y = 12, y - 1
        return ym

    # ── HTTP ──
    def _request(self, lawd_cd: str, deal_ymd: str) -> str:
        import httpx

        url = self.base_url + self._path
        query = {
            "serviceKey": self._api_key,   # 로그 출력 금지
            "LAWD_CD": lawd_cd,
            "DEAL_YMD": deal_ymd,
            "numOfRows": "1000",
            "pageNo": "1",
        }
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                resp = httpx.get(url, params=query, timeout=self._timeout)
                if resp.status_code == 429:
                    raise ProviderRateLimitError(provider=self.name)
                if resp.status_code in (401, 403):
                    raise ProviderAuthenticationError(provider=self.name)
                resp.raise_for_status()
                return resp.text
            except ProviderError:
                raise
            except httpx.TimeoutException as exc:
                last_exc = exc
                continue  # 재시도
            except httpx.HTTPError as exc:
                last_exc = exc
                break
        raise ProviderTimeoutError(str(last_exc) if last_exc else None, provider=self.name)

    # ── XML → 내부 DTO ──
    def _parse(self, xml_text: str) -> list[Transaction]:
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            raise InvalidAuctionDataError(f"잘못된 XML 응답: {exc}", provider=self.name) from exc

        # 오류 헤더 처리 (두 가지 스키마 형태 모두 대응)
        code = _find_text(root, ("resultCode", "returnReasonCode", "cmmMsgHeader/returnReasonCode"))
        msg = _find_text(root, ("resultMsg", "returnAuthMsg", "cmmMsgHeader/returnAuthMsg"))
        if code is not None and code not in ("00", "000"):
            if code in _RATE_CODES:
                raise ProviderRateLimitError(msg, provider=self.name)
            if code in _AUTH_CODES:
                raise ProviderAuthenticationError(msg, provider=self.name)
            raise InvalidAuctionDataError(f"MOLIT 오류 {code}: {msg}", provider=self.name)

        out: list[Transaction] = []
        for item in root.iter("item"):
            tx = _item_to_transaction(item, self.name)
            if tx is not None:
                out.append(tx)
        return out


# ─────────────── 파싱/유틸 ───────────────
def _t(item: ET.Element, *names: str) -> str | None:
    for n in names:
        el = item.find(n)
        if el is not None and el.text is not None and el.text.strip():
            return el.text.strip()
    return None


def _find_text(root: ET.Element, paths: tuple[str, ...]) -> str | None:
    for p in paths:
        el = root.find(".//" + p)
        if el is not None and el.text and el.text.strip():
            return el.text.strip()
    return None


def _item_to_transaction(item: ET.Element, source: str) -> Transaction | None:
    amount_raw = _t(item, "dealAmount", "거래금액")
    deal_price = None
    if amount_raw:
        digits = amount_raw.replace(",", "").strip()
        if digits.isdigit():
            deal_price = int(digits) * 10_000   # 만원 → 원

    year = _t(item, "dealYear", "년")
    month = _t(item, "dealMonth", "월")
    day = _t(item, "dealDay", "일")
    deal_date = None
    if year and month and day and year.isdigit() and month.isdigit() and day.isdigit():
        try:
            deal_date = date(int(year), int(month), int(day))
        except ValueError:
            deal_date = None

    area_raw = _t(item, "excluUseAr", "전용면적")
    try:
        exclusive_area = float(area_raw) if area_raw else None
    except ValueError:
        exclusive_area = None

    build_raw = _t(item, "buildYear", "건축년도")
    build_year = int(build_raw) if build_raw and build_raw.isdigit() else None

    canceled = (_t(item, "cdealType", "해제여부") or "").upper() in ("O", "Y", "해제")

    legal_dong = _t(item, "umdNm", "법정동")
    building_name = _t(item, "aptNm", "offiNm", "mhouseNm", "아파트", "단지명")
    jibun = _t(item, "jibun", "지번")
    road_name = _t(item, "roadNm", "도로명")
    address = " ".join(x for x in (legal_dong, jibun, building_name) if x) or None

    # 필수 최소치(거래금액/계약일 둘 다 없으면 무의미 → 스킵, 임의 생성 안 함)
    if deal_price is None and deal_date is None:
        return None

    return Transaction(
        sigungu=_t(item, "sggCd", "지역코드"),
        legal_dong=legal_dong,
        road_name=road_name,
        building_name=building_name,
        building_number=jibun,
        address=address,
        property_type="아파트",
        exclusive_area=exclusive_area,
        floor=_t(item, "floor", "층"),
        build_year=build_year,
        deal_price=deal_price,
        deal_date=deal_date,
        deal_type=_t(item, "dealingGbn", "거래유형"),
        canceled=canceled,
        source=source,
        source_url="https://www.data.go.kr/data/15126468/openapi.do",
    )


def _lawd_cd(params: TransactionSearchParams) -> str | None:
    # legal_dong_code(10자리)에서 앞 5자리 사용, 또는 sigungu 가 코드면 사용
    code = getattr(params, "legal_dong_code", None) or None
    if code:
        return code[:5]
    if params.sigungu and params.sigungu.isdigit():
        return params.sigungu[:5]
    return None


def _apply_filters(txs: list[Transaction], p: TransactionSearchParams) -> list[Transaction]:
    out = []
    for t in txs:
        if t.canceled:
            continue
        if p.exclusive_area_min is not None and (t.exclusive_area or 0) < p.exclusive_area_min:
            continue
        if p.exclusive_area_max is not None and t.exclusive_area is not None and t.exclusive_area > p.exclusive_area_max:
            continue
        if p.eupmyeondong and t.legal_dong and p.eupmyeondong not in t.legal_dong:
            continue
        out.append(t)
    out.sort(key=lambda t: (t.deal_date or date.min), reverse=True)
    return out
