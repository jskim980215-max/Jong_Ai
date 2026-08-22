"""FastAPI 진입점."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db
from .routers import admin, auctions, auth, recommend, reports, watchlist

app = FastAPI(
    title="대한민국 법원 경매물건 수집·분석 API",
    version="0.1.0-mvp",
    description=(
        "공식 데이터 우선 원칙. 현재 기본 소스는 라벨링된 SAMPLE 데이터이며, "
        "합법 소스 확보 시 수집 어댑터만 교체한다. 권리관계는 자동 확정하지 않는다."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 운영에서는 프론트 도메인으로 제한
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(auctions.router)
app.include_router(watchlist.router)
app.include_router(recommend.router)
app.include_router(reports.router)
app.include_router(admin.router)


@app.on_event("startup")
def _startup() -> None:
    init_db()


@app.get("/api/health")
def health():
    return {"status": "ok", "notice": "SAMPLE 데이터 기반 데모 · 공식 정보 아님"}


@app.get("/api/meta/regions")
def regions():
    """검색 필터용 시/도 목록 (참고)."""
    from .normalizer import _SIDO_TOKENS
    return {"sido": list(_SIDO_TOKENS)}


@app.get("/api/meta/property-types")
def property_types():
    return {"types": ["아파트", "오피스텔", "빌라", "단독주택", "다세대", "상가", "토지", "공장", "창고", "기타"]}
