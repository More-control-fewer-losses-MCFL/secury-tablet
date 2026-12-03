"""Manutenção x agendamento: reduz só as unidades em excesso e avisa o professor."""

from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.main import create_app
from armario_tablets.config import get_settings
from armario_tablets.integrations.google_mailer import AppsScriptMailer
from armario_tablets.models import (
    Booking,
    BookingStatus,
    Notification,
    Professor,
    Tablet,
    TabletStatus,
)
from armario_tablets.services.factory import build_services
from tests.factories import ACTIVE_BADGE, OTHER_ACTIVE_BADGE
from tests.schedule_helpers import TODAY, TOMORROW, book, professor_id

WEBAPP = "https://script.google.com/macros/s/AKfycb-test/exec"


def go_to_maintenance(svc, tablet_id, *, return_on=None, starts_on=TODAY):
    return svc.tablet_maintenance.start(
        tablet_id,
        "Tela trincada",
        starts_on=starts_on,
        return_on=return_on or TODAY + timedelta(days=5),
    )


def bookings(svc, day=TOMORROW):
    return {b.id: b for b in svc.schedule.list_bookings(day, day, include_cancelled=True)}


def notices(db, who):
    return list(
        db.scalars(
            select(Notification)
            .where(Notification.professor_id == professor_id(db, who))
            .order_by(Notification.id)
        )
    )


# ---------- só o excesso é reduzido ----------


def test_only_the_excess_units_are_cut_from_the_newest_booking(svc, db):
    first = book(svc, db, who="T-1", quantity=3)
    second = book(svc, db, who="T-2", quantity=2)  # reserva mais recente: 3 + 2 = 5 de 5

    result = go_to_maintenance(svc, 1)

    assert result.adjusted_bookings == 1 and result.cancelled_bookings == 0
    after = bookings(svc)
    assert after[first.id].quantity == 3 and after[first.id].adjustment_note is None
    assert after[second.id].quantity == 1
    assert after[second.id].original_quantity == 2
    assert "Reduzida de 2 para 1" in after[second.id].adjustment_note
    assert svc.schedule.availability(TOMORROW).parts[0].free == 0  # 3 + 1 = capacidade 4


def test_a_booking_that_still_fits_is_left_alone(svc, db):
    kept = book(svc, db, quantity=3)  # capacidade cai de 5 para 4: ainda cabe

    result = go_to_maintenance(svc, 1)

    assert result.adjusted_bookings == 0
    assert bookings(svc)[kept.id].quantity == 3
    assert notices(db, "T-1") == []


def test_nothing_changes_when_maintenance_ends_before_the_booking_day(svc, db):
    full = book(svc, db, quantity=5, day=TOMORROW + timedelta(days=3))

    result = go_to_maintenance(svc, 1, return_on=TODAY + timedelta(days=2))

    assert result.adjusted_bookings == 0
    assert bookings(svc, TOMORROW + timedelta(days=3))[full.id].quantity == 5
    assert notices(db, "T-1") == []


def test_booking_on_the_return_day_is_still_affected(svc, db):
    booking = book(svc, db, quantity=5, day=TODAY + timedelta(days=2))

    go_to_maintenance(svc, 1, return_on=TODAY + timedelta(days=2))

    assert bookings(svc, TODAY + timedelta(days=2))[booking.id].quantity == 4


def test_cut_spreads_to_older_bookings_and_cancels_when_it_reaches_zero(svc, db):
    oldest = book(svc, db, who="T-1", quantity=3)
    newest = book(svc, db, who="T-2", quantity=2)
    go_to_maintenance(svc, 1)
    go_to_maintenance(svc, 2)
    result = go_to_maintenance(svc, 3)  # capacidade 2: 5 reservados -> corta 3 no total

    after = bookings(svc)
    assert after[newest.id].status == BookingStatus.CANCELLED  # 2 -> 0
    assert after[oldest.id].quantity == 2  # 3 -> 2
    assert result.adjusted_bookings == 1 and result.cancelled_bookings == 0
    assert [n.kind for n in notices(db, "T-2")] == ["BOOKING_REDUCED", "BOOKING_CANCELLED"]


def test_full_shift_and_part_booking_are_reduced_where_the_part_overflows(svc, db):
    whole = book(svc, db, who="T-1", slot="T1", quantity=3)
    part = book(svc, db, who="T-2", slot="T1A", quantity=2)  # só a 1ª parte passa de 4

    go_to_maintenance(svc, 1)

    after = bookings(svc)
    assert after[whole.id].quantity == 3
    assert after[part.id].quantity == 1


def test_already_withdrawn_bookings_are_never_cut(svc, db):
    booking = book(svc, db, quantity=5)
    stored = db.get(Booking, booking.id)
    stored.status = BookingStatus.FULFILLED
    db.commit()

    result = go_to_maintenance(svc, 1)

    assert result.adjusted_bookings == 0
    assert bookings(svc)[booking.id].quantity == 5


def test_updating_the_dates_to_end_sooner_does_not_restore_the_cut(svc, db):
    booking = book(svc, db, quantity=5)
    go_to_maintenance(svc, 1)
    go_to_maintenance(svc, 1, return_on=TODAY)  # agora termina antes da reserva

    assert bookings(svc)[booking.id].quantity == 4


def test_ending_maintenance_does_not_touch_bookings(svc, db):
    booking = book(svc, db, quantity=5)
    go_to_maintenance(svc, 1)
    svc.tablet_maintenance.finish(1)

    assert bookings(svc)[booking.id].quantity == 4
    assert svc.schedule.availability(TOMORROW).capacity == 5


# ---------- capacidade por dia ----------


def test_capacity_follows_the_maintenance_window(svc, db):
    go_to_maintenance(svc, 1, return_on=TODAY + timedelta(days=2))

    assert svc.schedule.availability(TODAY + timedelta(days=2)).capacity == 4
    assert svc.schedule.availability(TODAY + timedelta(days=3)).capacity == 5
    calendar = {d.date: d.capacity for d in svc.schedule.calendar(2026, 12).days}
    assert calendar[TOMORROW] == 4 and calendar[TODAY + timedelta(days=3)] == 5


def test_new_booking_respects_the_reduced_capacity_of_the_day(svc, db):
    from armario_tablets.exceptions import BookingUnavailableError

    go_to_maintenance(svc, 1)
    with pytest.raises(BookingUnavailableError):
        book(svc, db, quantity=5)
    book(svc, db, quantity=4)


def test_overdue_tablet_still_counts_as_out_today_but_not_in_future_days(svc, db):
    tablet = db.get(Tablet, 1)
    tablet.status = TabletStatus.MAINTENANCE
    tablet.maintenance_starts_on = TODAY - timedelta(days=6)
    tablet.maintenance_return_on = TODAY - timedelta(days=2)  # prevista, mas não confirmada
    db.commit()

    assert svc.schedule.availability(TODAY).capacity == 4
    assert svc.schedule.availability(TOMORROW).capacity == 5


# ---------- aviso ao professor ----------


def test_professor_is_warned_on_the_site_with_what_changed(svc, db):
    book(svc, db, who="T-1", quantity=3)
    book(svc, db, who="T-2", quantity=2)
    go_to_maintenance(svc, 1)

    assert notices(db, "T-1") == []
    [notice] = notices(db, "T-2")
    assert notice.kind == "BOOKING_REDUCED"
    assert "reduzido de 2 para 1" in notice.message
    assert "08/12/2026" in notice.title
    assert notice.read_at is None and notice.email_status == "NO_EMAIL"


def test_fully_cancelled_booking_says_so(svc, db):
    book(svc, db, who="T-1", quantity=5)
    go_to_maintenance(svc, 1)
    go_to_maintenance(svc, 2)
    go_to_maintenance(svc, 3)
    go_to_maintenance(svc, 4)
    go_to_maintenance(svc, 5)

    kinds = [n.kind for n in notices(db, "T-1")]
    assert kinds[-1] == "BOOKING_CANCELLED"
    assert svc.schedule.list_bookings(TOMORROW, TOMORROW) == []


# ---------- e-mail ----------


def mail_services(db, hardware, settings, clock_state, *, token="segredo", handler=None):
    sent = []

    def respond(request):
        sent.append(request)
        return handler(request) if handler else httpx.Response(200, text="ok:email")

    mailer = AppsScriptMailer(
        WEBAPP, token, transport=httpx.MockTransport(respond), background=False
    )
    results = []
    services = build_services(
        db,
        hardware,
        settings,
        poll_interval_seconds=0.01,
        clock=lambda: clock_state["now"],
        mailer=mailer,
        email_result_recorder=lambda key, ok: results.append((key, ok)),
    )
    return services, sent, results


def test_email_is_sent_with_the_token_after_the_change(
    db, hardware, settings, services, clock_state
):
    svc, sent, results = mail_services(db, hardware, settings, clock_state)
    db.get(Professor, professor_id(db, "T-2")).email = "bruno@escola.example"
    db.commit()
    book(svc, db, who="T-1", quantity=3)
    book(svc, db, who="T-2", quantity=2)

    go_to_maintenance(svc, 1)

    [request] = sent
    payload = request.read().decode()
    assert '"token":"segredo"' in payload.replace(" ", "")
    assert "bruno@escola.example" in payload and "[Secury Tablet]" in payload
    assert results == [(notices(db, "T-2")[0].id, True)]
    assert (
        notices(db, "T-2")[0].email_status == "QUEUED"
    )  # o gravador de teste não atualiza o banco


def test_a_professor_without_email_gets_no_email(db, hardware, settings, services, clock_state):
    svc, sent, _ = mail_services(db, hardware, settings, clock_state)
    book(svc, db, who="T-1", quantity=5)

    go_to_maintenance(svc, 1)

    assert sent == []
    assert notices(db, "T-1")[0].email_status == "NO_EMAIL"


def test_failed_email_never_undoes_the_maintenance(db, hardware, settings, services, clock_state):
    svc, sent, results = mail_services(
        db, hardware, settings, clock_state, handler=lambda r: httpx.Response(500, text="erro")
    )
    db.get(Professor, professor_id(db, "T-1")).email = "ana@escola.example"
    db.commit()
    booking = book(svc, db, who="T-1", quantity=5)

    result = go_to_maintenance(svc, 1)

    assert result.status == "MAINTENANCE"
    assert bookings(svc)[booking.id].quantity == 4
    assert results == [(notices(db, "T-1")[0].id, False)]


def test_email_is_marked_disabled_when_the_mailer_is_not_configured(svc, db):
    db.get(Professor, professor_id(db, "T-1")).email = "ana@escola.example"
    db.commit()
    book(svc, db, who="T-1", quantity=5)

    go_to_maintenance(svc, 1)

    assert notices(db, "T-1")[0].email_status == "DISABLED"


# ---------- API ----------


@pytest.fixture
def client(db, settings, svc):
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


def teacher_headers(client, badge):
    assert client.post("/terminal/authorize", headers=admin_headers(client)).status_code == 200
    response = client.post("/auth/rfid", json={"badge_uid": badge})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_maintenance_endpoint_reports_the_adjusted_bookings(client, svc, db):
    book(svc, db, who="T-1", quantity=5)
    body = {
        "reason": "Tela trincada",
        "starts_on": TODAY.isoformat(),
        "return_on": (TODAY + timedelta(days=5)).isoformat(),
    }

    response = client.post("/tablets/1/maintenance", json=body, headers=admin_headers(client))

    assert response.status_code == 200
    assert response.json()["adjusted_bookings"] == 1
    assert response.json()["cancelled_bookings"] == 0


def test_professor_reads_and_marks_notices_as_read(client, svc, db):
    book(svc, db, who="T-1", quantity=5)
    go_to_maintenance(svc, 1)

    listing = client.get("/notifications", headers=teacher_headers(client, ACTIVE_BADGE)).json()
    assert listing["unread"] == 1
    notice = listing["items"][0]
    assert notice["read"] is False and "reduzido" in notice["title"]

    read = client.post(
        f"/notifications/{notice['id']}/read", headers=teacher_headers(client, ACTIVE_BADGE)
    )
    assert read.status_code == 200 and read.json()["read"] is True
    again = client.get("/notifications", headers=teacher_headers(client, ACTIVE_BADGE)).json()
    assert again["unread"] == 0 and len(again["items"]) == 1
    only_unread = client.get(
        "/notifications",
        params={"unread_only": True},
        headers=teacher_headers(client, ACTIVE_BADGE),
    ).json()
    assert only_unread["items"] == []


def test_a_professor_cannot_read_someone_elses_notice(client, svc, db):
    book(svc, db, who="T-1", quantity=5)
    go_to_maintenance(svc, 1)
    notice_id = notices(db, "T-1")[0].id

    other = teacher_headers(client, OTHER_ACTIVE_BADGE)
    assert client.get("/notifications", headers=other).json() == {"unread": 0, "items": []}
    assert client.post(f"/notifications/{notice_id}/read", headers=other).status_code == 404


def test_read_all_and_admin_have_no_notices(client, svc, db):
    book(svc, db, who="T-1", quantity=5)
    go_to_maintenance(svc, 1)
    go_to_maintenance(svc, 2)

    headers = teacher_headers(client, ACTIVE_BADGE)
    assert client.get("/notifications", headers=headers).json()["unread"] == 2
    assert client.post("/notifications/read-all", headers=headers).json() == {"marked": 2}
    assert client.get("/notifications", headers=headers).json()["unread"] == 0
    admin = admin_headers(client)
    assert client.get("/notifications", headers=admin).json() == {"unread": 0, "items": []}
    assert client.post("/notifications/1/read", headers=admin).status_code == 403
    assert client.get("/notifications").status_code == 401


def test_deleting_a_professor_cancels_future_bookings_and_clears_notices(client, svc, db):
    booking = book(svc, db, who="T-2", quantity=2)
    target = professor_id(db, "T-2")
    for tablet_id in (1, 2, 3, 4):
        go_to_maintenance(svc, tablet_id)
    assert db.scalars(select(Notification).where(Notification.professor_id == target)).all()

    deleted = client.post(
        f"/admin/professors/{target}/delete",
        json={"registration": "T-2"},
        headers=admin_headers(client),
    )

    assert deleted.status_code == 204
    db.expire_all()
    assert db.scalars(select(Notification).where(Notification.professor_id == target)).all() == []
    stored = bookings(svc)[booking.id]
    assert stored.status == BookingStatus.CANCELLED
    assert "usuário excluído" in stored.adjustment_note
    assert svc.schedule.availability(TOMORROW).parts[0].reserved == 0
