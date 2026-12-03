"""Monta o retrato que vai para a planilha: tablets, aba Agenda e aba Usuários.

O MySQL continua sendo a fonte; a planilha só espelha. Aqui nada é escrito no banco e
nada sai dos dados de login além do nome de usuário: senha, hash, crachá (UID) e e-mail
de contato **não** vão para a planilha, que é compartilhada por link.
"""

from datetime import date, datetime, time, timedelta

from armario_tablets.integrations.google_tablet_sheet import (
    AgendaRow,
    SheetSnapshot,
    UserRow,
    snapshot_of,
)
from armario_tablets.models import Booking, BookingStatus, CheckoutSession, SessionStatus
from armario_tablets.repositories.booking_repository import BookingRepository
from armario_tablets.repositories.checkout_repository import CheckoutRepository
from armario_tablets.repositories.professor_repository import ProfessorRepository
from armario_tablets.repositories.tablet_repository import TabletRepository
from armario_tablets.utils.datetime_utils import LOCAL_TZ, to_local
from armario_tablets.utils.schedule_rules import part_window, parts_of, slot_label, slot_times

PAST_DAYS = 30  # a aba Agenda mostra os últimos 30 dias e os próximos dias agendáveis
NO_BOOKING = "Sem agendamento"


def _iso(moment: datetime | None) -> str:
    local = to_local(moment)
    return local.isoformat(timespec="seconds") if local else ""


def _professor_fields(professor) -> tuple[str, str]:
    if professor.is_deleted:
        return professor.name, ""  # "Usuário removido", sem matrícula
    return professor.name, professor.registration


def _booking_status(booking: Booking, session: CheckoutSession | None) -> str:
    if booking.status == BookingStatus.CANCELLED:
        return "Cancelado"
    if booking.status == BookingStatus.SCHEDULED:
        return "Agendado"
    if session is not None and session.status == SessionStatus.COMPLETED:
        return "Devolvido"
    return "Retirado"


def _booking_row(booking: Booking, session: CheckoutSession | None) -> AgendaRow:
    name, registration = _professor_fields(booking.professor)
    windows = tuple(
        (start.isoformat(timespec="seconds"), end.isoformat(timespec="seconds"))
        for start, end in (
            part_window(booking.booking_date, part) for part in parts_of(booking.slot)
        )
    )
    return AgendaRow(
        day=booking.booking_date,
        when=f"{slot_label(booking.slot)} · {slot_times(booking.slot)}",
        professor=name,
        registration=registration,
        class_name=booking.class_name,
        purpose=booking.purpose,
        quantity=booking.quantity,
        status=_booking_status(booking, session),
        withdrawn_at=_iso(session.started_at) if session else "",
        returned_at=_iso(session.completed_at) if session and session.completed_at else "",
        note=booking.adjustment_note or "",
        windows=windows,
    )


def _walk_up_row(session: CheckoutSession) -> AgendaRow:
    name, registration = _professor_fields(session.professor)
    started = to_local(session.started_at)
    completed = session.status == SessionStatus.COMPLETED
    return AgendaRow(
        day=started.date(),
        when=NO_BOOKING,
        professor=name,
        registration=registration,
        class_name=session.class_name or "",
        purpose=session.purpose,
        quantity=session.requested_quantity,
        status="Devolvido" if completed else "Retirado",
        withdrawn_at=_iso(session.started_at),
        returned_at=_iso(session.completed_at) if session.completed_at else "",
    )


def _sort_key(row: AgendaRow) -> tuple[date, str, str]:
    start = row.windows[0][0] if row.windows else row.withdrawn_at
    return row.day, start, row.professor


def build_agenda(
    bookings: BookingRepository,
    checkouts: CheckoutRepository,
    *,
    today: date,
    max_days_ahead: int,
) -> tuple[AgendaRow, ...]:
    first = today - timedelta(days=PAST_DAYS)
    last = today + timedelta(days=max_days_ahead)
    sessions = checkouts.list_withdrawn_since(datetime.combine(first, time.min, tzinfo=LOCAL_TZ))
    by_booking: dict[int, CheckoutSession] = {}
    walk_ups: list[CheckoutSession] = []
    for session in sessions:
        if session.booking_id is None:
            walk_ups.append(session)
        else:
            by_booking.setdefault(session.booking_id, session)
    rows = [_booking_row(b, by_booking.get(b.id)) for b in bookings.list_between(first, last)]
    rows += [_walk_up_row(s) for s in walk_ups]
    return tuple(sorted(rows, key=_sort_key))


def build_users(professors: ProfessorRepository) -> tuple[UserRow, ...]:
    return tuple(
        UserRow(
            name=professor.name,
            registration=professor.registration,
            username=username or "",
            status="Ativo" if professor.active else "Inativo",
            created_on=to_local(professor.created_at).date().isoformat(),
        )
        for professor, username in professors.list_with_usernames()
    )


def build_sheet_snapshot(
    *,
    tablets: TabletRepository,
    bookings: BookingRepository,
    checkouts: CheckoutRepository,
    professors: ProfessorRepository,
    today: date,
    max_days_ahead: int,
) -> SheetSnapshot:
    return SheetSnapshot(
        tablets=tuple(snapshot_of(tablets.list_all())),
        agenda=build_agenda(bookings, checkouts, today=today, max_days_ahead=max_days_ahead),
        users=build_users(professors),
    )
