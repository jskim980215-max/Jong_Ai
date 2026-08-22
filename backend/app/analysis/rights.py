"""권리분석 보조 + 위험도 + AI 요약(규칙 기반).

절대 원칙: 권리관계를 확정적으로 단정하지 않는다.
자동 판정이 불가능한 항목은 "⚠ 전문가 또는 원문서 확인 필요"로 표기한다.
"""
from __future__ import annotations

from ..models import AuctionCase

# 권리분석 체크리스트 표준 항목 (STEP 9)
_CHECKLIST_ITEMS = [
    "말소기준권리", "근저당", "압류", "가압류", "가처분", "전세권", "임차권",
    "대항력", "우선변제권", "소액임차인", "임차보증금", "인수되는 권리 가능성",
    "법정지상권 관련 가능성", "유치권 주장 여부", "토지별도등기", "대지권",
    "분묘기지권", "지분경매", "특별매각조건",
]


def build_rights_checklist(case: AuctionCase) -> list[dict]:
    """각 항목의 상태를 반환. 원문 미확인 항목은 '확인 필요'."""
    conditions = _collect_conditions(case)
    items = []
    for name in _CHECKLIST_ITEMS:
        status = "확인 필요"
        note = "⚠ 전문가 또는 원문서(등기사항전부증명서·매각물건명세서) 확인 필요"

        if name == "임차보증금":
            deposits = [t.deposit for t in case.tenants if t.deposit]
            if deposits:
                status = "데이터 있음"
                note = f"신고 보증금 합계(참고): {sum(deposits):,}원 — 실제 인수여부는 확인 필요"
        elif name == "대항력":
            if case.tenants:
                note = "임차인 존재 — 전입일/확정일자 대비 말소기준권리로 대항력 판단 필요(확인 필요)"
        elif name in ("법정지상권 관련 가능성", "분묘기지권", "유치권 주장 여부"):
            if any(name.split()[0] in c or name[:3] in c for c in conditions):
                status = "주의"
                note = f"특이사항에 관련 문구 감지 — 원문 확인 필요: {conditions}"
        elif name == "특별매각조건":
            if conditions:
                status = "주의"
                note = f"특별매각조건/특이사항: {conditions}"

        items.append({"item": name, "status": status, "note": note})
    return items


def assess_risk(case: AuctionCase) -> dict:
    """위험도 점수(0~15, 높을수록 안전). 감점 사유를 flags 로 명시."""
    points = 15
    flags: list[str] = []
    conditions = _collect_conditions(case)

    if case.tenants:
        points -= 3
        flags.append("임차인 존재 — 대항력/보증금 인수 여부 확인 필요")
    for kw, penalty, label in [
        ("유치권", 4, "유치권 주장 여부 — 인수 위험"),
        ("법정지상권", 4, "법정지상권 성립 여지"),
        ("분묘기지권", 2, "분묘기지권 가능성"),
        ("지분", 3, "지분경매 — 온전한 소유권 아님"),
        ("대항력", 3, "대항력 있는 임차인 가능성"),
    ]:
        if any(kw in c for c in conditions):
            points -= penalty
            flags.append(label)

    if case.property_type == "토지":
        points -= 1
        flags.append("토지 — 지상권/현황 확인 필요")

    if (case.failed_bid_count or 0) >= 3:
        points -= 1
        flags.append("유찰 과다(3회+) — 물건 하자 가능성")

    points = max(0, min(15, points))
    reason = "위험요소 없음(자동 감지 기준)" if not flags else f"감지된 위험요소 {len(flags)}건 반영"
    return {"risk_points": points, "flags": flags, "reason": reason}


def build_ai_summary(case: AuctionCase) -> dict:
    """규칙 기반 요약(‘AI 분석’ 자리). 확정적 법률판단을 하지 않는다."""
    from .engine import compute_discount_rate

    disc = compute_discount_rate(case)
    risk = assess_risk(case)

    pros: list[str] = []
    if disc is not None and disc <= 70:
        pros.append(f"감정가 대비 낮은 최저매각가격(할인율 {disc}%)")
    if (case.failed_bid_count or 0) >= 1:
        pros.append(f"유찰 {case.failed_bid_count}회로 가격 하락")
    if case.property_ and case.property_.exclusive_area:
        pros.append(f"전용면적 {case.property_.exclusive_area}㎡")

    one_line = "가격 메리트가 있으나 권리관계·임차인 확인이 필요한 물건" if risk["flags"] \
        else "가격·권리 측면에서 비교적 무난하나 원문서 확인은 필수"

    return {
        "one_line": one_line,
        "pros": pros or ["확인된 장점 데이터 부족"],
        "risks": risk["flags"] or ["자동 감지된 특이 위험요소 없음(원문 확인 필요)"],
        "must_check": [
            "매각물건명세서", "현황조사서", "감정평가서",
            "등기사항전부증명서", "현장조사",
        ],
        "disclaimer": "본 요약은 보조 참고용이며 권리관계를 확정하지 않습니다. 최종 판단은 원문서로 직접 확인하세요.",
    }


def site_visit_checklist() -> list[str]:
    return [
        "실제 점유자/거주자 확인 (공실 여부)",
        "관리비·체납 내역 확인",
        "누수·균열 등 하자 육안 점검",
        "주차·채광·소음 등 실사용 환경",
        "주변 시세·거래 활발도 확인",
        "관리사무소/이웃 탐문",
        "우편물·전기계량기 등 점유 흔적",
    ]


def _collect_conditions(case: AuctionCase) -> list[str]:
    """특이/특별매각조건 문구 수집 (문서 extracted_text 및 향후 필드 연계)."""
    conds: list[str] = list(case.special_conditions or [])
    for d in case.documents:
        if d.extracted_text:
            conds.append(d.extracted_text)
    return conds
