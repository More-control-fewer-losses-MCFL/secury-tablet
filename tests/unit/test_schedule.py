"""Agendamento de tablets: turnos, capacidade, cancelamento e ligação com a retirada."""

from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.main import create_app
from armario_tablets.config import get_settings
from armario_tablets.exceptions import (
    BookingForbiddenError,
    BookingInvalidError,
    BookingStateError,
    BookingUnavailableError,
    InsufficientAvailabilityError,
)
from armario_tablets.models import BookingStatus, Professor, Tablet, TabletStatus
from armario_tablets.services.factory import build_services
from armario_tablets.utils.schedule_rules import Part, part_at, parts_of, slot_times
from tests.factories import ACTIVE_BADGE, CABINET_CODE, OTHER_ACTIVE_BADGE, all_tags, tag_for

# Segunda-feira, 10:00 em Brasília (UTC-3) = parte 1 do turno 1.
NOW = datetime(2026, 12, 7, 13, 0, tzinfo=UTC)
TODAY = date(2026, 12, 7)
TOMORROW = date(2026, 12, 8)


@pytest.fixture
def clock_state():
    return {"now": NOW}


@pytest.fixture
def svc(db, hardware, settings, services, clock_state):
    """Serviços com relógio controlado (o banco já foi preenchido pela fixture `services`)."""
    return build_services(
        db, hardware, settings, poll_interval_seconds=0.01, clock=lambda: clock_state["now"]
    )


def professor_id(db, registration):
    return db.query(Professor).filter_by(registration=registration).one().id


def book(svc, db, *, who="T-1", day=TOMORROW, slot="T1", quantity=2, created_by="professor"):
    return svc.schedule.create(
        professor_id=professor_id(db, who),
        day=day,
        slot=slot,
        quantity=quantity,
        purpose="Aula de pesquisa",
        class_name="9A",
        created_by=created_by,
    )


# ---------- regras de horário ----------


def test_slots_cover_the_expected_parts():
    assert parts_of("T1") == (Part.P1, Part.P2)
    assert parts_of("T1A") == (Part.P1,)
    assert parts_of("T2B") == (Part.P4,)
    assert slot_times("T1") == "07:30–11:30 e 13:00–14:30"
    assert slot_times("T2") == "14:45–17:00 e 18:00–21:45"


@pytest.mark.parametrize(
    "hour,minute,expected",
    [
        (7, 29, None),
        (7, 30, Part.P1),
        (11, 29, Part.P1),
        (11, 30, None),
        (12, 59, None),
        (13, 0, Part.P2),
        (14, 30, None),
        (14, 45, Part.P3),
        (17, 0, None),
        (18, 0, Part.P4),
        (21, 44, Part.P4),
        (21, 45, None),
    ],
)
def test_part_at_uses_local_time(hour, minute, expected):
    utc_hour = hour + 3  # Brasília é UTC-3 (sem horário de verão)
    moment = datetime(2026, 12, 7, utc_hour % 24, minute, tzinfo=UTC)
    assert part_at(moment) == expected


# ---------- criar e disponibilidade ----------


def test_booking_reduces_free_tablets_in_each_covered_part(svc, db):
    booking = book(svc, db, slot="T1", quantity=2)
    assert booking.status == BookingStatus.SCHEDULED
    assert booking.times == "07:30–11:30 e 13:00–14:30"

    day = svc.schedule.availability(TOMORROW)
    free = {p.code: p.free for p in day.parts}
    assert free == {"P1": 3, "P2": 3, "P3": 5, "P4": 5}
    by_slot = {s.code: s.free for s in day.slots}
    assert by_slot["T1"] == 3 and by_slot["T1A"] == 3 and by_slot["T2"] == 5


def test_partial_slots_can_be_booked_separately_by_the_same_professor(svc, db):
    book(svc, db, slot="T1A", quantity=1)
    book(svc, db, slot="T1B", quantity=1)
    assert len(svc.schedule.list_bookings(TOMORROW, TOMORROW)) == 2


def test_same_professor_cannot_overlap_own_bookings(svc, db):
    book(svc, db, slot="T1A", quantity=1)
    with pytest.raises(BookingUnavailableError):
        book(svc, db, slot="T1", quantity=1)


def test_cannot_book_more_than_free_tablets(svc, db):
    book(svc, db, who="T-1", slot="T1", quantity=3)
    with pytest.raises(BookingUnavailableError) as error:
        book(svc, db, who="T-2", slot="T1A", quantity=3)
    assert "2" in str(error.value)
    # Outra parte do dia continua livre.
    book(svc, db, who="T-2", slot="T2", quantity=5)


def test_maintenance_tablets_do_not_count_as_capacity(svc, db):
    db.get(Tablet, 1).status = TabletStatus.MAINTENANCE
    db.commit()
    assert svc.schedule.availability(TOMORROW).capacity == 4
    with pytest.raises(BookingUnavailableError):
        book(svc, db, quantity=5)


def test_dates_outside_the_window_are_rejected(svc, db):
    with pytest.raises(BookingInvalidError):
        book(svc, db, day=date(2026, 12, 6))
    with pytest.raises(BookingInvalidError):
        book(svc, db, day=date(2027, 6, 1))


def test_today_only_allows_slots_that_have_not_ended(svc, db, clock_state):
    # 10:00: a 1ª parte do turno 1 ainda não acabou, então dá para reservar.
    book(svc, db, day=TODAY, slot="T1A", quantity=1)
    # 15:00: a 1ª parte do turno 1 já terminou.
    clock_state["now"] = datetime(2026, 12, 7, 18, 0, tzinfo=UTC)
    with pytest.raises(BookingInvalidError):
        book(svc, db, who="T-2", day=TODAY, slot="T1A", quantity=1)
    book(svc, db, who="T-2", day=TODAY, slot="T2B", quantity=1)


def test_inactive_professor_cannot_book(svc, db):
    from armario_tablets.exceptions import ProfessorInactiveError

    with pytest.raises(ProfessorInactiveError):
        book(svc, db, who="T-9")


# ---------- cancelar ----------


def test_cancel_frees_the_tablets(svc, db):
    booking = book(svc, db, slot="T1", quantity=4)
    owner = professor_id(db, "T-1")

    cancelled = svc.schedule.cancel(booking.id, professor_id=owner)

    assert cancelled.status == BookingStatus.CANCELLED
    assert svc.schedule.availability(TOMORROW).parts[0].free == 5
    assert svc.schedule.list_bookings(TOMORROW, TOMORROW) == []
    assert len(svc.schedule.list_bookings(TOMORROW, TOMORROW, include_cancelled=True)) == 1


def test_only_the_owner_or_admin_can_cancel(svc, db):
    booking = book(svc, db)
    with pytest.raises(BookingForbiddenError):
        svc.schedule.cancel(booking.id, professor_id=professor_id(db, "T-2"))
    assert svc.schedule.cancel(booking.id, professor_id=None).status == BookingStatus.CANCELLED


def test_cancelled_booking_cannot_be_cancelled_again(svc, db):
    booking = book(svc, db)
    svc.schedule.cancel(booking.id, professor_id=None)
    with pytest.raises(BookingStateError):
        svc.schedule.cancel(booking.id, professor_id=None)


# ---------- calendário ----------


def test_calendar_summarizes_each_day(svc, db):
    book(svc, db, slot="T1", quantity=2)
    book(svc, db, who="T-2", slot="T2A", quantity=1)

    calendar = svc.schedule.calendar(2026, 12)

    assert calendar.month == "2026-12"
    assert len(calendar.days) == 31
    day = next(d for d in calendar.days if d.date == TOMORROW)
    assert day.bookings == 2
    assert day.reserved == {"P1": 2, "P2": 2, "P3": 1, "P4": 0}
    assert next(d for d in calendar.days if d.date == TODAY).bookings == 0


def test_calendar_handles_december_boundary(svc):
    assert len(svc.schedule.calendar(2026, 2).days) == 28
    assert len(svc.schedule.calendar(2026, 12).days) == 31


# ---------- ligação com a retirada ----------


def request(svc, badge, quantity):
    return svc.checkout.request_checkout(badge, quantity, "Aula", "9A", CABINET_CODE)


def test_walk_up_withdrawal_only_gets_tablets_not_reserved_for_now(svc, db):
    book(svc, db, who="T-1", day=TODAY, slot="T1", quantity=3)  # reservado agora (10:00)

    assert svc.schedule.reserved_by_others_now(professor_id(db, "T-2")) == 3
    with pytest.raises(InsufficientAvailabilityError) as error:
        request(svc, OTHER_ACTIVE_BADGE, 3)
    assert "reservados" in str(error.value)

    session = request(svc, OTHER_ACTIVE_BADGE, 2)
    assert session.requested_quantity == 2


def test_professor_with_booking_can_take_reserved_tablets_and_booking_is_fulfilled(svc, db):
    booking = book(svc, db, who="T-1", day=TODAY, slot="T1", quantity=3)

    assert svc.schedule.reserved_by_others_now(professor_id(db, "T-1")) == 0
    session = request(svc, ACTIVE_BADGE, 3)
    present = all_tags() - {tag_for(1), tag_for(2), tag_for(3)}
    svc.checkout.confirm_checkout(session.session_id, "evt-booking-001", present)

    fulfilled = svc.schedule.list_bookings(TODAY, TODAY)[0]
    assert fulfilled.id == booking.id
    assert fulfilled.status == BookingStatus.FULFILLED


def test_booking_outside_its_part_does_not_block_withdrawals(svc, db, clock_state):
    book(svc, db, who="T-1", day=TODAY, slot="T2", quantity=5)  # turno 2: ainda não começou
    assert svc.schedule.reserved_by_others_now(professor_id(db, "T-2")) == 0
    assert request(svc, OTHER_ACTIVE_BADGE, 5).requested_quantity == 5


def test_cancelled_booking_does_not_block_withdrawals(svc, db):
    booking = book(svc, db, who="T-1", day=TODAY, slot="T1", quantity=5)
    svc.schedule.cancel(booking.id, professor_id=None)
    assert request(svc, OTHER_ACTIVE_BADGE, 5).requested_quantity == 5


def test_no_reservation_lookup_between_parts(svc, db, clock_state):
    book(svc, db, who="T-1", day=TODAY, slot="T1", quantity=5)
    clock_state["now"] = datetime(2026, 12, 7, 15, 30, tzinfo=UTC)  # 12:30, intervalo
    assert svc.schedule.reserved_by_others_now(professor_id(db, "T-2")) == 0


# ---------- API ----------


@pytest.fixture
def client(db, hardware, settings, svc):
    settings.admin_password = SecretStr("test-administrator-password")
    settings.admin_token_secret = SecretStr("a" * 32)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_services] = lambda: svc
    with TestClient(app) as test_client:
        yield test_client


def admin_headers(client):
    token = client.post(
        "/admin/login", json={"username": "admin", "password": "test-administrator-password"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def teacher_headers(client, badge=ACTIVE_BADGE):
    assert client.post("/terminal/authorize", headers=admin_headers(client)).status_code == 200
    response = client.post("/auth/rfid", json={"badge_uid": badge})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


BODY = {
    "date": "2026-12-08",
    "slot": "T1A",
    "quantity": 2,
    "purpose": "Aula de pesquisa",
    "class_name": "9A",
}


def test_schedule_endpoints_require_login(client):
    assert client.get("/schedule/catalog").status_code == 401
    assert client.post("/bookings", json=BODY).status_code == 401


def test_professor_books_and_sees_only_own_bookings(client):
    created = client.post("/bookings", json=BODY, headers=teacher_headers(client))
    assert created.status_code == 201
    assert created.json()["professor_name"] == "Ana Teste"
    assert created.json()["created_by"] == "professor"

    listing = {"start": "2026-12-01", "end": "2026-12-31"}
    # O login por crachá vale só para o último professor do terminal: pede o token na hora.
    other = client.get(
        "/bookings", params=listing, headers=teacher_headers(client, OTHER_ACTIVE_BADGE)
    )
    assert other.status_code == 200 and other.json() == []
    mine = client.get("/bookings", params=listing, headers=teacher_headers(client))
    assert mine.status_code == 200 and len(mine.json()) == 1
    everyone = client.get("/bookings", params=listing, headers=admin_headers(client))
    assert everyone.status_code == 200 and len(everyone.json()) == 1


def test_professor_cannot_book_for_someone_else(client, db):
    other_id = professor_id(db, "T-2")
    response = client.post(
        "/bookings", json={**BODY, "professor_id": other_id}, headers=teacher_headers(client)
    )
    assert response.status_code == 403


def test_admin_books_for_a_professor_and_must_name_one(client, db):
    admin = admin_headers(client)
    assert client.post("/bookings", json=BODY, headers=admin).status_code == 422
    created = client.post(
        "/bookings", json={**BODY, "professor_id": professor_id(db, "T-2")}, headers=admin
    )
    assert created.status_code == 201
    assert created.json()["created_by"] == "admin"
    assert created.json()["professor_name"] == "Bruno Teste"


def test_class_name_is_required(client):
    headers = teacher_headers(client)
    assert (
        client.post("/bookings", json={**BODY, "class_name": "  "}, headers=headers).status_code
        == 422
    )


def test_booking_above_capacity_returns_409(client):
    response = client.post(
        "/bookings", json={**BODY, "quantity": 6}, headers=teacher_headers(client)
    )
    assert response.status_code == 409


def test_cancel_endpoint_checks_owner(client):
    booking_id = client.post("/bookings", json=BODY, headers=teacher_headers(client)).json()["id"]
    url = f"/bookings/{booking_id}/cancel"

    assert client.post(url, headers=teacher_headers(client, OTHER_ACTIVE_BADGE)).status_code == 403
    done = client.post(url, headers=teacher_headers(client))
    assert done.status_code == 200 and done.json()["status"] == "CANCELLED"
    assert client.post(url, headers=teacher_headers(client)).status_code == 409
    assert client.post("/bookings/9999/cancel", headers=teacher_headers(client)).status_code == 404


def test_catalog_availability_and_calendar_endpoints(client):
    headers = teacher_headers(client)
    client.post("/bookings", json=BODY, headers=headers)

    catalog = client.get("/schedule/catalog", headers=headers).json()
    assert [s["code"] for s in catalog["slots"]] == ["T1", "T1A", "T1B", "T2", "T2A", "T2B"]
    assert catalog["max_days_ahead"] == 60

    day = client.get(
        "/schedule/availability", params={"date": "2026-12-08"}, headers=headers
    ).json()
    assert day["capacity"] == 5
    assert day["parts"][0]["free"] == 3

    month = client.get("/schedule/calendar", params={"month": "2026-12"}, headers=headers).json()
    assert next(d for d in month["days"] if d["date"] == "2026-12-08")["bookings"] == 1
    assert (
        client.get("/schedule/calendar", params={"month": "2026-13"}, headers=headers).status_code
        == 422
    )


def test_availability_shows_reserved_now(client, svc, db):
    book(svc, db, who="T-2", day=TODAY, slot="T1", quantity=2)
    response = client.get("/tablets/available", headers=teacher_headers(client))
    assert response.json()["reserved_now"] == 2
