"""초기화 + 샘플 수집 + 데모 관리자 계정 생성 CLI.

사용: python -m seed   (backend 디렉터리에서)
"""
from __future__ import annotations

from sqlalchemy import select

from app.database import SessionLocal, init_db
from app.ingest import run_collection
from app.models import User
from app.security import hash_password


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        # 데모 관리자 계정
        if not db.scalar(select(User).where(User.email == "admin@example.com")):
            db.add(User(email="admin@example.com", hashed_password=hash_password("admin1234"), is_admin=True))
            db.commit()
            print("생성: admin@example.com / admin1234 (관리자)")

        log = run_collection(db, "sample")
        print(f"샘플 수집 완료 → fetched={log.fetched_count} created={log.created_count} "
              f"changed={log.changed_count} errors={log.error_count}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
