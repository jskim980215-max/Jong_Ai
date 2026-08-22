#!/usr/bin/env sh
# 배포 시작 스크립트: 마이그레이션 → 시드 → 서버 기동.
# Render 등은 $PORT 를 주입하므로 반드시 그 포트로 바인딩한다(없으면 8000).
set -e

echo "[start] alembic upgrade head"
alembic upgrade head

echo "[start] seed (idempotent)"
python -m seed || echo "[start] seed skipped/failed (계속 진행)"

echo "[start] launching uvicorn on port ${PORT:-8000}"
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
