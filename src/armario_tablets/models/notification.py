from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from armario_tablets.database.base import Base
from armario_tablets.utils.datetime_utils import utcnow


class NotificationKind(StrEnum):
    BOOKING_REDUCED = "BOOKING_REDUCED"
    BOOKING_CANCELLED = "BOOKING_CANCELLED"


class Notification(Base):
    """Aviso para um professor, mostrado no site (e enviado por e-mail quando há e-mail)."""

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_professor_id", "professor_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    professor_id: Mapped[int] = mapped_column(ForeignKey("professors.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(String(500))
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # NO_EMAIL: professor sem e-mail · QUEUED: envio pedido · SENT · FAILED
    email_status: Mapped[str] = mapped_column(String(10), default="NO_EMAIL")
