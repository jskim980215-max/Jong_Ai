"""MolitTransactionProvider 단위 테스트: 파싱/가격변환/에러(키·XML·resultCode)."""
from __future__ import annotations

from datetime import date

import pytest

from app.providers.errors import (
    InvalidAuctionDataError,
    ProviderAuthenticationError,
    ProviderConfigError,
)
from app.providers.molit import MolitTransactionProvider
from app.providers.transactions import TransactionSearchParams

_OK_XML = """<?xml version="1.0" encoding="UTF-8"?>
<response><header><resultCode>000</resultCode><resultMsg>OK</resultMsg></header>
<body><items>
<item><aptNm>범어롯데캐슬</aptNm><dealAmount> 80,000</dealAmount>
<dealYear>2026</dealYear><dealMonth>7</dealMonth><dealDay>15</dealDay>
<excluUseAr>84.97</excluUseAr><floor>12</floor><buildYear>2015</buildYear>
<umdNm>범어동</umdNm><jibun>123-4</jibun><sggCd>27260</sggCd>
<dealingGbn>중개거래</dealingGbn></item>
</items><numOfRows>10</numOfRows><pageNo>1</pageNo><totalCount>1</totalCount></body></response>"""

_ERR_XML = """<?xml version="1.0" encoding="UTF-8"?>
<OpenAPI_ServiceResponse><cmmMsgHeader>
<returnAuthMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</returnAuthMsg>
<returnReasonCode>30</returnReasonCode></cmmMsgHeader></OpenAPI_ServiceResponse>"""


def test_no_api_key_pending():
    prov = MolitTransactionProvider(api_key="")
    assert prov.is_ready is False
    with pytest.raises(ProviderConfigError):
        prov.get_transactions(TransactionSearchParams(legal_dong_code="2726010100"))


def test_parse_ok_and_price_conversion():
    prov = MolitTransactionProvider(api_key="dummy")
    txs = prov._parse(_OK_XML)
    assert len(txs) == 1
    t = txs[0]
    assert t.deal_price == 800_000_000     # 80,000 만원 → 원
    assert t.deal_date == date(2026, 7, 15)
    assert t.exclusive_area == 84.97
    assert t.building_name == "범어롯데캐슬"
    assert t.build_year == 2015
    assert t.canceled is False


def test_parse_error_code_maps_to_auth():
    prov = MolitTransactionProvider(api_key="dummy")
    with pytest.raises(ProviderAuthenticationError):
        prov._parse(_ERR_XML)


def test_parse_bad_xml():
    prov = MolitTransactionProvider(api_key="dummy")
    with pytest.raises(InvalidAuctionDataError):
        prov._parse("<not><valid></xml>")


def test_parse_empty_items():
    prov = MolitTransactionProvider(api_key="dummy")
    xml = ('<response><header><resultCode>000</resultCode></header>'
           '<body><items></items></body></response>')
    assert prov._parse(xml) == []


def test_lawd_cd_uses_first_5_digits():
    from app.providers.molit import _lawd_cd
    p = TransactionSearchParams(legal_dong_code="2726010100")
    assert _lawd_cd(p) == "27260"
