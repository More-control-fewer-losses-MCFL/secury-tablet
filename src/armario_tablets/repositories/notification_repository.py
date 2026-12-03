from sqlalchemy import func, select
from sqlalchemy.orm import Session

from armario_tablets.models import Notification


class NotificationRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, notification: Notification) -> Notification:
        self._db.add(notification)
        self._db.flush()
        return notification

    def get(self, notification_id: int) -> Notification | None:
        return self._db.get(Notification, notification_id)

    def list_for(
        self, professor_id: int, *, unread_only: bool = False, limit: int = 50
    ) -> list[Notification]:
        query = select(Notification).where(Notification.professor_id == professor_id)
        if unread_only:
            query = query.where(Notification.read_at.is_(None))
        query = query.order_by(Notification.created_at.desc(), Notification.id.desc())
        return list(self._db.scalars(query.limit(limit)))

    def count_unread(self, professor_id: int) -> int:
        query = (
            select(func.count())
            .select_from(Notification)
            .where(Notification.professor_id == professor_id, Notification.read_at.is_(None))
        )
        return self._db.scalar(query) or 0

    def unread_for(self, professor_id: int) -> list[Notification]:
        return self.list_for(professor_id, unread_only=True, limit=500)
