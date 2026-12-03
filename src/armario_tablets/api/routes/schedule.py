"""Agendamento de tablets: horários, disponibilidade, calendário e reservas."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from armario_tablets.api.deps import get_services
from armario_tablets.api.operational_auth import Principal, require_principal
from armario_tablets.schemas.booking_schema import (
    BookingIn,
    BookingOut,
    CalendarOut,
    DayAvailabilityOut,
    ScheduleCatalogOut,
)
from armario_tablets.services.factory import Services

router = APIRouter(tags=["agendamento"], dependencies=[Depends(require_principal)])

MAX_LIST_DAYS = 93


@router.get("/schedule/catalog", response_model=ScheduleCatalogOut)
def schedule_catalog(services: Services = Depends(get_services)) -> ScheduleCatalogOut:
    """Turnos, partes do dia e horários que podem ser agendados."""
    return services.schedule.catalog()


@router.get("/schedule/availability", response_model=DayAvailabilityOut)
def day_availability(day: date = Query(alias="date"), services: Services = Depends(get_services)):
    """Quantos tablets ainda estão livres em cada parte e em cada opção, no dia."""
    return services.schedule.availability(day)


@router.get("/schedule/calendar", response_model=CalendarOut)
def month_calendar(
    month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    services: Services = Depends(get_services),
) -> CalendarOut:
    """Resumo do mês: quantas reservas e quantos tablets reservados por dia e parte."""
    year, number = month.split("-")
    return services.schedule.calendar(int(year), int(number))


@router.get("/bookings", response_model=list[BookingOut])
def list_bookings(
    start: date,
    end: date,
    professor_id: int | None = None,
    include_cancelled: bool = False,
    principal: Principal = Depends(require_principal),
    services: Services = Depends(get_services),
) -> list[BookingOut]:
    """Admin vê todas as reservas; professor vê só as suas."""
    if end < start or end - start > timedelta(days=MAX_LIST_DAYS):
        raise HTTPException(422, f"Informe um período de até {MAX_LIST_DAYS} dias.")
    owner = principal.professor_id if principal.role != "admin" else professor_id
    return services.schedule.list_bookings(
        start, end, professor_id=owner, include_cancelled=include_cancelled
    )


@router.post("/bookings", response_model=BookingOut, status_code=201)
def create_booking(
    body: BookingIn,
    principal: Principal = Depends(require_principal),
    services: Services = Depends(get_services),
) -> BookingOut:
    if principal.role == "admin":
        if body.professor_id is None:
            raise HTTPException(422, "Informe o professor do agendamento.")
        professor_id = body.professor_id
    else:
        if body.professor_id is not None and body.professor_id != principal.professor_id:
            raise HTTPException(403, "Não é permitido agendar em nome de outro professor.")
        professor_id = principal.professor_id
    return services.schedule.create(
        professor_id=professor_id,
        day=body.date,
        slot=body.slot,
        quantity=body.quantity,
        purpose=body.purpose,
        class_name=body.class_name,
        created_by=principal.role,
    )


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(
    booking_id: int,
    principal: Principal = Depends(require_principal),
    services: Services = Depends(get_services),
) -> BookingOut:
    owner = None if principal.role == "admin" else principal.professor_id
    return services.schedule.cancel(booking_id, professor_id=owner)
