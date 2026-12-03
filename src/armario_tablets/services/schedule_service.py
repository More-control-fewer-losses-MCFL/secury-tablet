"""Agendamento de tablets por dia e turno.

Cada reserva vale para as partes do dia que o turno escolhido cobre. A capacidade de
uma parte é o número de tablets fora de manutenção; o que já foi reservado (ou já
retirado por uma reserva) sai dessa conta. A reserva guarda só a quantidade: os
tablets físicos são escolhidos na hora da retirada.
"""

from collections import defaultdict
from collections.abc import Callable
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from armario_tablets.database.session import unit_of_work
from armario_tablets.exceptions import (
    BookingForbiddenError,
    BookingInvalidError,
    BookingNotFoundError,
    BookingStateError,
    BookingUnavailableError,
    ProfessorInactiveError,
    ProfessorNotFoundError,
)
from armario_tablets.models import Booking, BookingStatus, Professor
from armario_tablets.repositories.booking_repository import BookingRepository
from armario_tablets.repositories.tablet_repository import TabletRepository
from armario_tablets.schemas.booking_schema import (
    BookingOut,
    CalendarDayOut,
    CalendarOut,
    DayAvailabilityOut,
    PartOut,
    ScheduleCatalogOut,
    SlotOut,
)
from armario_tablets.services.cabinet_service import CabinetService
from armario_tablets.utils.datetime_utils import LOCAL_TZ, utcnow
from armario_tablets.utils.schedule_rules import (
    PART_BY_CODE,
    PARTS,
    SLOTS,
    Part,
    part_at,
    part_window,
    parts_of,
    slot_times,
)


class ScheduleService:
    def __init__(
        self,
        db: Session,
        bookings: BookingRepository,
        tablets: TabletRepository,
        cabinets: CabinetService,
        cabinet_code: str,
        max_days_ahead: int = 60,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self._db = db
        self._bookings = bookings
        self._tablets = tablets
        self._cabinets = cabinets
        self._cabinet_code = cabinet_code
        self._max_days = max_days_ahead
        self._clock = clock

    # ---------- consultas ----------

    def today(self) -> date:
        return self._clock().astimezone(LOCAL_TZ).date()

    def catalog(self) -> ScheduleCatalogOut:
        return ScheduleCatalogOut(
            parts=[self._part_out(info.code, 0, 0) for info in PARTS],
            slots=[
                SlotOut(code=s.code, label=s.label, times=slot_times(s.code), parts=list(s.parts))
                for s in SLOTS
            ],
            max_days_ahead=self._max_days,
        )

    def availability(self, day: date) -> DayAvailabilityOut:
        capacity = self._tablets.count_schedulable()
        reserved = self._reserved_by_part(self._bookings.list_on(day))
        free = {part: max(capacity - reserved[part], 0) for part in Part}
        return DayAvailabilityOut(
            date=day,
            capacity=capacity,
            parts=[self._part_out(i.code, reserved[i.code], free[i.code]) for i in PARTS],
            slots=[
                SlotOut(
                    code=s.code,
                    label=s.label,
                    times=slot_times(s.code),
                    parts=list(s.parts),
                    free=min(free[p] for p in s.parts),
                )
                for s in SLOTS
            ],
        )

    def calendar(self, year: int, month: int) -> CalendarOut:
        first = date(year, month, 1)
        last = (date(year + (month == 12), month % 12 + 1, 1)) - timedelta(days=1)
        by_day: dict[date, list[Booking]] = defaultdict(list)
        for booking in self._bookings.list_between(
            first, last, statuses=(BookingStatus.SCHEDULED, BookingStatus.FULFILLED)
        ):
            by_day[booking.booking_date].append(booking)
        days = []
        for offset in range((last - first).days + 1):
            day = first + timedelta(days=offset)
            items = by_day.get(day, [])
            reserved = self._reserved_by_part(items)
            days.append(
                CalendarDayOut(
                    date=day,
                    bookings=len(items),
                    reserved={part.value: reserved[part] for part in Part},
                )
            )
        return CalendarOut(
            month=f"{year:04d}-{month:02d}",
            capacity=self._tablets.count_schedulable(),
            days=days,
        )

    def list_bookings(
        self,
        start: date,
        end: date,
        *,
        professor_id: int | None = None,
        include_cancelled: bool = False,
    ) -> list[BookingOut]:
        statuses = None if include_cancelled else (BookingStatus.SCHEDULED, BookingStatus.FULFILLED)
        return [
            BookingOut.from_model(b)
            for b in self._bookings.list_between(
                start, end, professor_id=professor_id, statuses=statuses
            )
        ]

    # ---------- criar e cancelar ----------

    def create(
        self,
        *,
        professor_id: int,
        day: date,
        slot: str,
        quantity: int,
        purpose: str,
        class_name: str,
        created_by: str,
    ) -> BookingOut:
        parts = parts_of(slot)
        with unit_of_work(self._db):
            professor = self._db.get(Professor, professor_id)
            if professor is None:
                raise ProfessorNotFoundError("Professor não cadastrado.")
            if not professor.active:
                raise ProfessorInactiveError("O cadastro do professor está inativo.")
            # Trava o armário: dois agendamentos simultâneos são tratados um de cada vez.
            self._cabinets.get_by_code(self._cabinet_code, for_update=True)
            self._validate_window(day, parts)

            existing = self._bookings.list_on(day)
            if any(
                b.professor_id == professor_id
                and b.status == BookingStatus.SCHEDULED
                and set(parts_of(b.slot)) & set(parts)
                for b in existing
            ):
                raise BookingUnavailableError(
                    "Você já tem um agendamento que ocupa esse horário. Cancele-o antes."
                    if created_by == "professor"
                    else "O professor já tem um agendamento que ocupa esse horário."
                )
            capacity = self._tablets.count_schedulable()
            reserved = self._reserved_by_part(existing)
            free = min(capacity - reserved[part] for part in parts)
            if quantity > max(free, 0):
                raise BookingUnavailableError(
                    f"Só há {max(free, 0)} tablet(s) livre(s) nesse horário; você pediu {quantity}."
                )
            booking = self._bookings.add(
                Booking(
                    professor_id=professor_id,
                    booking_date=day,
                    slot=slot,
                    quantity=quantity,
                    purpose=purpose,
                    class_name=class_name,
                    status=BookingStatus.SCHEDULED,
                    created_by=created_by,
                )
            )
            booking.professor = professor
            return BookingOut.from_model(booking)

    def cancel(self, booking_id: int, *, professor_id: int | None) -> BookingOut:
        """Cancela uma reserva. `professor_id=None` é o admin (pode cancelar qualquer uma)."""
        with unit_of_work(self._db):
            booking = self._bookings.get(booking_id, for_update=True)
            if booking is None:
                raise BookingNotFoundError("Agendamento não encontrado.")
            if professor_id is not None and booking.professor_id != professor_id:
                raise BookingForbiddenError("Esse agendamento é de outro professor.")
            if booking.status != BookingStatus.SCHEDULED:
                raise BookingStateError(
                    "Só dá para cancelar agendamento que ainda não foi retirado."
                )
            booking.status = BookingStatus.CANCELLED
            booking.cancelled_at = utcnow()
            return BookingOut.from_model(booking)

    # ---------- ligação com a retirada ----------

    def reserved_by_others_now(self, professor_id: int | None) -> int:
        """Tablets reservados e ainda não retirados na parte do dia em andamento.

        Não conta as reservas do próprio professor. Com `professor_id=None` conta todas.
        """
        now = self._clock()
        part = part_at(now)
        if part is None:
            return 0
        return sum(
            b.quantity
            for b in self._bookings.list_on(self.today(), (BookingStatus.SCHEDULED,))
            if part in parts_of(b.slot) and b.professor_id != professor_id
        )

    def booking_id_now(self, professor_id: int) -> int | None:
        """Reserva agendada do professor para a parte do dia em andamento, se houver."""
        part = part_at(self._clock())
        if part is None:
            return None
        for booking in self._bookings.list_on(self.today(), (BookingStatus.SCHEDULED,)):
            if booking.professor_id == professor_id and part in parts_of(booking.slot):
                return booking.id
        return None

    def mark_fulfilled(self, booking_id: int) -> None:
        booking = self._bookings.get(booking_id)
        if booking is not None and booking.status == BookingStatus.SCHEDULED:
            booking.status = BookingStatus.FULFILLED

    # ---------- internos ----------

    def _validate_window(self, day: date, parts: tuple[Part, ...]) -> None:
        now = self._clock()
        today = self.today()
        if day < today:
            raise BookingInvalidError("Não é possível agendar em uma data que já passou.")
        if day > today + timedelta(days=self._max_days):
            raise BookingInvalidError(f"Só é possível agendar até {self._max_days} dias à frente.")
        if day == today and any(part_window(day, part)[1] <= now for part in parts):
            raise BookingInvalidError("Esse horário de hoje já terminou.")

    @staticmethod
    def _reserved_by_part(bookings: list[Booking]) -> dict[Part, int]:
        reserved: dict[Part, int] = dict.fromkeys(Part, 0)
        for booking in bookings:
            for part in parts_of(booking.slot):
                reserved[part] += booking.quantity
        return reserved

    @staticmethod
    def _part_out(code: Part, reserved: int, free: int) -> PartOut:
        info = PART_BY_CODE[code]
        return PartOut(
            code=code,
            shift=info.shift,
            start=f"{info.start:%H:%M}",
            end=f"{info.end:%H:%M}",
            label=info.label,
            reserved=reserved,
            free=free,
        )
