"""알림 서비스 (분리된 인터페이스).

MVP: 웹(인앱 큐)/이메일(콘솔 stub) 채널. 추후 카카오/텔레그램/디스코드/푸시를
동일 인터페이스로 추가한다. 신규 조건충족 물건 발견 시 호출된다.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

# 인앱(웹) 알림 인메모리 큐 (MVP; 운영은 DB/Redis 큐로 대체)
_INAPP_QUEUE: list[dict] = []


class NotificationChannel(ABC):
    name: str

    @abstractmethod
    def send(self, *, user_id: int, title: str, body: str, meta: dict | None = None) -> bool: ...


class WebChannel(NotificationChannel):
    name = "web"

    def send(self, *, user_id: int, title: str, body: str, meta: dict | None = None) -> bool:
        _INAPP_QUEUE.append({
            "user_id": user_id, "title": title, "body": body,
            "meta": meta or {}, "created_at": datetime.utcnow().isoformat(), "read": False,
        })
        return True


class EmailChannel(NotificationChannel):
    name = "email"

    def send(self, *, user_id: int, title: str, body: str, meta: dict | None = None) -> bool:
        # MVP stub: 실제 SMTP/SES 연동 자리. 콘솔 출력으로 대체.
        print(f"[EMAIL→user:{user_id}] {title}\n{body}")
        return True


class NotificationService:
    def __init__(self, channels: list[NotificationChannel] | None = None):
        self.channels = channels or [WebChannel(), EmailChannel()]

    def notify(self, *, user_id: int, title: str, body: str, meta: dict | None = None) -> dict:
        sent = {}
        for ch in self.channels:
            try:
                sent[ch.name] = ch.send(user_id=user_id, title=title, body=body, meta=meta)
            except Exception as exc:  # noqa: BLE001
                sent[ch.name] = False
                print(f"[NOTIFY-ERROR:{ch.name}] {exc}")
        return sent


def get_inapp_notifications(user_id: int) -> list[dict]:
    return [n for n in _INAPP_QUEUE if n["user_id"] == user_id]


service = NotificationService()
