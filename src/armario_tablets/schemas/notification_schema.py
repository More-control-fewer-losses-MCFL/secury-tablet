from datetime import datetime

from pydantic import BaseModel


class NotificationOut(BaseModel):
    id: int
    kind: str
    title: str
    message: str
    booking_id: int | None
    created_at: datetime
    read: bool

    @classmethod
    def from_model(cls, notification) -> "NotificationOut":
        return cls(
            id=notification.id,
            kind=notification.kind,
            title=notification.title,
            message=notification.message,
            booking_id=notification.booking_id,
            created_at=notification.created_at,
            read=notification.read_at is not None,
        )


class NotificationListOut(BaseModel):
    unread: int
    items: list[NotificationOut]
