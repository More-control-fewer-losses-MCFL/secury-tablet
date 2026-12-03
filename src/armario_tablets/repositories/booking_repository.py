from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from armario_tablets.models import Booking, BookingStatus

# Contam para a capacidade do dia: reservado (ainda não retirado) e já retirado.
COUNTING_STATUSES = (BookingStatus.SCHEDULED, BookingStatus.FULFILLED)


class BookingRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, booking: Booking) -> Booking:
        self._db.add(booking)
        self._db.flush()
        return booking

    def get(self, booking_id: int, for_update: bool = False) -> Booking | None:
        query = (
            select(Booking).where(Booking.id == booking_id).options(joinedload(Booking.professor))
        )
        if for_update:
            query = query.with_for_update(of=Booking)
        return self._db.scalar(query)

    def list_on(self, day: date, statuses: tuple[str, ...] = COUNTING_STATUSES) -> list[Booking]:
        query = (
            select(Booking)
            .where(Booking.booking_date == day, Booking.status.in_(statuses))
            .options(joinedload(Booking.professor))
            .order_by(Booking.id)
        )
        return list(self._db.scalars(query))

    def list_between(
        self,
        start: date,
        end: date,
        *,
        professor_id: int | None = None,
        statuses: tuple[str, ...] | None = None,
    ) -> list[Booking]:
        query = (
            select(Booking)
            .where(Booking.booking_date >= start, Booking.booking_date <= end)
            .options(joinedload(Booking.professor))
            .order_by(Booking.booking_date, Booking.slot, Booking.id)
        )
        if professor_id is not None:
            query = query.where(Booking.professor_id == professor_id)
        if statuses is not None:
            query = query.where(Booking.status.in_(statuses))
        return list(self._db.scalars(query))
