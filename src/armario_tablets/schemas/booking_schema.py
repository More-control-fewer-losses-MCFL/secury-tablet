from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from armario_tablets.utils.schedule_rules import Slot, slot_label, slot_times


class BookingIn(BaseModel):
    date: date
    slot: Slot
    quantity: int = Field(gt=0, le=50)
    purpose: str = Field(min_length=3, max_length=200)
    class_name: str = Field(max_length=100)
    # Só o admin pode agendar em nome de outro professor.
    professor_id: int | None = None

    @field_validator("purpose")
    @classmethod
    def _clean_purpose(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("Informe a finalidade.")
        return value

    @field_validator("class_name")
    @classmethod
    def _require_class_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Informe a turma.")
        return value


class BookingOut(BaseModel):
    id: int
    date: date
    slot: str
    slot_label: str
    times: str
    quantity: int
    original_quantity: int
    adjustment_note: str | None
    purpose: str
    class_name: str
    status: str
    professor_id: int
    professor_name: str
    registration: str
    created_by: str
    created_at: datetime

    @classmethod
    def from_model(cls, booking) -> "BookingOut":
        return cls(
            id=booking.id,
            date=booking.booking_date,
            slot=booking.slot,
            slot_label=slot_label(booking.slot),
            times=slot_times(booking.slot),
            quantity=booking.quantity,
            original_quantity=booking.original_quantity,
            adjustment_note=booking.adjustment_note,
            purpose=booking.purpose,
            class_name=booking.class_name,
            status=booking.status,
            professor_id=booking.professor_id,
            professor_name=booking.professor.name,
            registration=booking.professor.registration,
            created_by=booking.created_by,
            created_at=booking.created_at,
        )


class PartOut(BaseModel):
    code: str
    shift: int
    start: str
    end: str
    label: str
    reserved: int = 0
    free: int = 0


class SlotOut(BaseModel):
    code: str
    label: str
    times: str
    parts: list[str]
    free: int = 0


class DayAvailabilityOut(BaseModel):
    date: date
    capacity: int
    parts: list[PartOut]
    slots: list[SlotOut]


class CalendarDayOut(BaseModel):
    date: date
    capacity: int  # tablets que podem ser reservados no dia (descontada a manutenção)
    bookings: int  # reservas que ainda contam (agendadas + já retiradas)
    reserved: dict[str, int]  # tablets reservados por parte do dia


class CalendarOut(BaseModel):
    month: str
    capacity: int
    days: list[CalendarDayOut]


class ScheduleCatalogOut(BaseModel):
    parts: list[PartOut]
    slots: list[SlotOut]
    max_days_ahead: int
