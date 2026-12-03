from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from armario_tablets.database.base import Base
from armario_tablets.models.professor import Professor
from armario_tablets.utils.datetime_utils import utcnow


class BookingStatus(StrEnum):
    SCHEDULED = "SCHEDULED"  # reservado, ainda não retirado
    FULFILLED = "FULFILLED"  # o professor retirou os tablets
    CANCELLED = "CANCELLED"


class Booking(Base):
    """Reserva de uma quantidade de tablets para um dia e um turno (ou parte dele)."""

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("status IN ('SCHEDULED','FULFILLED','CANCELLED')", name="status_valid"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        Index("ix_bookings_booking_date", "booking_date"),
        Index("ix_bookings_professor_id", "professor_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    professor_id: Mapped[int] = mapped_column(ForeignKey("professors.id"))
    booking_date: Mapped[date] = mapped_column(Date)
    slot: Mapped[str] = mapped_column(String(3))
    quantity: Mapped[int] = mapped_column(Integer)
    # Quantidade pedida originalmente; só difere de `quantity` se a reserva foi reduzida
    # porque tablets entraram em manutenção.
    original_quantity: Mapped[int] = mapped_column(Integer)
    adjustment_note: Mapped[str | None] = mapped_column(String(300))
    purpose: Mapped[str] = mapped_column(String(200))
    class_name: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(12), default=BookingStatus.SCHEDULED)
    created_by: Mapped[str] = mapped_column(String(10), default="professor")  # professor | admin
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    professor: Mapped[Professor] = relationship()
